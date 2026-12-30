"""One small database layer for two engines: SQL Server (browse it in SSMS) and SQLite (one local file, nothing to install).

`python db/setup_db.py` creates the tables and writes configs/database.local.json, which says where the data is. SQL Server
uses Windows sign-in, so no database password is stored anywhere. The app never creates a database by itself: if it is
missing, the page says so instead of starting empty.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOCAL_CONFIG = ROOT / "configs" / "database.local.json"
SCHEMA = ROOT / "db" / "schema_sqlserver.sql"
SQLSERVER = {"engine": "sqlserver", "server": "localhost", "database": "ShopNovaCopilot", "driver": "ODBC Driver 18 for SQL Server"}
SQLITE = {"engine": "sqlite", "path": "data/db/shopnova.db"}


class DatabaseError(RuntimeError):
    """The database cannot be opened or used. The message holds no connection details."""


class DuplicateError(DatabaseError):
    """A value that must be unique already exists."""


def config_path() -> Path:
    return Path(os.environ.get("SHOPNOVA_DB_CONFIG") or LOCAL_CONFIG)


def utc_text(value: datetime | None) -> str | None:
    """Times are stored in UTC, without an offset, in a form both engines accept."""
    return None if value is None else value.astimezone(timezone.utc).replace(tzinfo=None).isoformat()


def utc_time(value) -> datetime | None:
    if value is None:
        return None
    return (value if isinstance(value, datetime) else datetime.fromisoformat(value)).replace(tzinfo=timezone.utc)


def sqlite_schema() -> str:
    """The same tables for SQLite, derived from the SQL Server file so that the two cannot drift apart."""
    sql = SCHEMA.read_text(encoding="utf-8")
    sql = re.sub(r"--[^\n]*", "", sql)
    sql = re.sub(r"IF OBJECT_ID\('dbo\.\w+'\) IS NULL CREATE TABLE dbo\.", "CREATE TABLE IF NOT EXISTS ", sql)
    sql = re.sub(r",\s*INDEX \w+ \([^)]*\)", "", sql).replace("dbo.", "")
    sql = re.sub(r"INT IDENTITY\(1,1\) NOT NULL CONSTRAINT \w+ PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT", sql)
    sql = re.sub(r"CONSTRAINT \w+ (REFERENCES|DEFAULT|UNIQUE|PRIMARY KEY)", r"\1", sql)
    sql = re.sub(r"(username\s+)NVARCHAR\(30\)(\s+NOT NULL)", r"\1TEXT COLLATE NOCASE\2", sql)
    sql = re.sub(r"(email\s+)NVARCHAR\(254\)", r"\1TEXT COLLATE NOCASE", sql)
    return re.sub(r"\b(N?VARCHAR\((\d+|MAX)\)|DATETIME2\(\d\)|DATE\b)", "TEXT", sql)


class Database:
    def __init__(self, config: dict):
        self.config = config
        self.engine = config["engine"]
        if self.engine not in {"sqlserver", "sqlite"}:
            raise DatabaseError("Unknown database engine")

    @classmethod
    def open(cls) -> "Database":
        try:
            db = cls(json.loads(config_path().read_text(encoding="utf-8")))
        except (OSError, ValueError, KeyError):
            raise DatabaseError("The database is not set up. Run: python db/setup_db.py") from None
        return db

    def _connect(self, *, create: bool = False):
        if self.engine == "sqlite":
            path = ROOT / self.config["path"]
            if not create and not path.is_file():
                raise DatabaseError("The database file is missing. Restore it, or run: python db/setup_db.py")
            path.parent.mkdir(parents=True, exist_ok=True)
            con = sqlite3.connect(path, timeout=10)
            con.execute("PRAGMA foreign_keys = ON")
            return con
        import pyodbc                                    # only needed for SQL Server
        c = self.config
        return pyodbc.connect(f"DRIVER={{{c['driver']}}};SERVER={c['server']};DATABASE={c['database']};"
                              "Trusted_Connection=yes;Encrypt=yes;TrustServerCertificate=yes", timeout=5)

    @contextmanager
    def transaction(self, *, create: bool = False):
        """Everything inside is saved together, or not at all."""
        try:
            con = self._connect(create=create)
        except DatabaseError:
            raise
        except Exception as exc:
            raise DatabaseError(f"Cannot connect to the database ({type(exc).__name__})") from None
        try:
            yield con
            con.commit()
        except Exception as exc:
            con.rollback()
            if type(exc).__name__ == "IntegrityError":
                raise DuplicateError("The value already exists") from None
            if type(exc).__module__ in {"pyodbc", "sqlite3"}:
                raise DatabaseError(f"The database refused the request ({type(exc).__name__})") from None
            raise
        finally:
            con.close()

    def run(self, sql: str, params: tuple = ()) -> int:
        with self.transaction() as con:
            return con.execute(sql, params).rowcount

    def query(self, sql: str, params: tuple = ()) -> list[dict]:
        with self.transaction() as con:
            cur = con.execute(sql, params)
            names = [d[0] for d in cur.description]
            return [dict(zip(names, row)) for row in cur.fetchall()]

    def create_tables(self) -> None:
        with self.transaction(create=True) as con:
            if self.engine == "sqlite":
                con.executescript(sqlite_schema())
            else:
                con.execute(SCHEMA.read_text(encoding="utf-8"))
