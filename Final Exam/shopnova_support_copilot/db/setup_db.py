"""Create the database and copy the project's data into it.

  python db/setup_db.py                                 one local SQLite file, nothing to install
  python db/setup_db.py --sqlserver                     SQL Server on this computer (open it in SSMS)
  python db/setup_db.py --sqlserver --server .\\SQLEXPRESS --database ShopNovaCopilot
Running it again refreshes policies and tickets from the project files. Accounts, notes and the usage log are kept.
"""
import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from copilot.database import SQLITE, SQLSERVER, Database, DatabaseError, config_path, utc_text  # noqa: E402
from copilot.kb_backend import load_policies  # noqa: E402
from copilot.memory import JSONMemoryStore  # noqa: E402
from copilot.storage import SQLMemoryStore, differences, import_policies, load_policies_from_db  # noqa: E402

TABLES = ("Users", "Policies", "PolicySentences", "PolicyExceptions", "PolicyDecisions", "PolicyConditions", "Tickets", "Notes", "UsageEvents")


def create_database(cfg: dict) -> None:
    """CREATE DATABASE on SQL Server, only when the name is free or already belongs to this app."""
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,60}", cfg["database"]) or cfg["database"].lower() in {"master", "model", "msdb", "tempdb"}:
        raise DatabaseError("Use a simple database name: letters, digits and _")
    import pyodbc
    try:
        con = pyodbc.connect(f"DRIVER={{{cfg['driver']}}};SERVER={cfg['server']};DATABASE=master;Trusted_Connection=yes;"
                             "Encrypt=yes;TrustServerCertificate=yes", timeout=5, autocommit=True)
    except pyodbc.Error as exc:
        raise DatabaseError(f"Cannot connect to SQL Server '{cfg['server']}' ({type(exc).__name__}). Is the service running?") from None
    try:
        if con.execute("SELECT DB_ID(?)", cfg["database"]).fetchval() is None:
            con.execute(f"CREATE DATABASE [{cfg['database']}]")
            print(f"Created database {cfg['database']}")
            return
        names = {r[0] for r in con.execute(f"SELECT name FROM [{cfg['database']}].sys.tables")}
        if names and not {"Policies", "PolicySentences", "Users"} <= names:
            raise DatabaseError(f"Database {cfg['database']} belongs to something else. Choose another name with --database")
    finally:
        con.close()


def import_history(db: Database, app: dict) -> None:
    """Notes and usage lines from version 1.2, once: a table that already has rows is left alone."""
    notes, log = ROOT / app["memory_path"], ROOT / "data/events/events.jsonl"
    if notes.is_file() and not db.query("SELECT memory_id FROM Notes"):
        store = SQLMemoryStore(db)
        for m in JSONMemoryStore(notes)._read():
            store.add(m)
    if log.is_file() and not db.query("SELECT event_id FROM UsageEvents"):
        for line in log.read_text(encoding="utf-8").splitlines():
            try:
                e = json.loads(line)
                values = (utc_text(datetime.fromisoformat(e["time"])), e["event"], e.get("request_id", ""), e.get("status"),
                          e.get("review_kind"), ",".join(e.get("policies", [])), e.get("latency_ms"))
            except (ValueError, KeyError):
                continue
            db.run("INSERT INTO UsageEvents (event_time, event, request_id, status, review_kind, policies, latency_ms) "
                   "VALUES (?,?,?,?,?,?,?)", values)


def setup(cfg: dict, *, history: bool = True) -> dict:
    app = json.loads((ROOT / "configs/app_config.json").read_text(encoding="utf-8"))
    rows = load_policies(ROOT / app["kb_path"])
    vi = json.loads((ROOT / "data/policies_vi.json").read_text(encoding="utf-8"))
    if cfg["engine"] == "sqlserver":
        create_database(cfg)
    db = Database(cfg)
    db.create_tables()
    with db.transaction() as con:                       # all or nothing: a failed import keeps the old policies
        import_policies(con, rows, vi)
        for ticket, title in app["tickets"].items():
            con.execute("DELETE FROM Tickets WHERE ticket_id = ?", (ticket,))
            con.execute("INSERT INTO Tickets (ticket_id, title) VALUES (?, ?)", (ticket, title))
    if history:
        import_history(db, app)
    back, vi_back = load_policies_from_db(db)
    if differences(back, rows) or vi_back != vi:
        raise DatabaseError("The policies read back from the database are not the ones in the project files")
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    return {t: db.query(f"SELECT COUNT(*) AS n FROM {t}")[0]["n"] for t in TABLES}


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--sqlserver", action="store_true")
    a.add_argument("--server", default=SQLSERVER["server"])
    a.add_argument("--database", default=SQLSERVER["database"])
    a.add_argument("--driver", default=SQLSERVER["driver"])
    o = a.parse_args()
    cfg = {"engine": "sqlserver", "server": o.server, "database": o.database, "driver": o.driver} if o.sqlserver else dict(SQLITE)
    try:
        counts = setup(cfg)
    except DatabaseError as exc:
        raise SystemExit(f"NOT READY: {exc}")
    print(f"READY: {cfg['engine']}, {cfg.get('database') or cfg['path']}")
    print("\n".join(f"  {t}: {n} rows" for t, n in counts.items()))
