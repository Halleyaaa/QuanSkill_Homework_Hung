import json
import os
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "db")]
os.environ["SHOPNOVA_DB_CONFIG"] = str(ROOT / "tests" / "no-database.json")        # never the real one

from copilot.database import Database  # noqa: E402
from copilot.factory import build_service  # noqa: E402
from setup_db import setup  # noqa: E402


@pytest.fixture(scope="session")
def ready_database(tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "ready.db"
    os.environ["SHOPNOVA_DB_CONFIG"] = str(path.with_suffix(".json"))
    setup({"engine": "sqlite", "path": str(path)}, history=False)
    return path


@pytest.fixture(autouse=True)
def database(ready_database, tmp_path, monkeypatch):
    """A fresh copy for every test."""
    copy = tmp_path / "test.db"
    shutil.copy(ready_database, copy)
    config = tmp_path / "database.json"
    config.write_text(json.dumps({"engine": "sqlite", "path": str(copy)}), encoding="utf-8")
    monkeypatch.setenv("SHOPNOVA_DB_CONFIG", str(config))
    return Database.open()


@pytest.fixture
def service(tmp_path):
    return build_service(memory_path=tmp_path / "memory.json")
