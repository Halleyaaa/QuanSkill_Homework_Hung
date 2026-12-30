"""Local recovery drill (a SIMULATION on a disposable copy; the real project is not touched).

  python release/recovery_check.py      writes release/recovery_log.md
The copy uses its own SQLite database, so SQL Server is not needed and not touched.
1 healthy start -> 2 database file missing -> 3 file restored -> 4 an account and a saved note survive a restart
"""
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = """
import sys
from streamlit.testing.v1 import AppTest
at = AppTest.from_file('app.py', default_timeout=30).run()
print('page error shown: ' + at.error[0].value if at.error else 'page started: ' + at.title[0].value)
sys.exit(1 if at.exception else 0)
"""
OPEN = ("import sys; sys.path.insert(0, 'src')\nfrom copilot.accounts import Accounts\nfrom copilot.database import Database\n"
        "from copilot.memory import save_explicit_memory, write_policy\nfrom copilot.storage import SQLMemoryStore\n"
        "db = Database.open(); s = SQLMemoryStore(db)\n")
SAVE = OPEN + ("Accounts(db).register('drill', 'Recovery Drill', 'drill@example.com', sys.argv[1], sys.argv[1])\n"
               "save_explicit_memory(s, write_policy('Answer in bullet points', 'preference', explicit=True), 'agent', 'drill')\n"
               "print('saved 1 account and 1 preference')")
READ = OPEN + ("print('after restart:', Accounts(db).sign_in('drill', sys.argv[1])['username'], "
               "[m.text for m in s.list_for_scope('agent', 'drill')])")


def leave_out(folder, names):
    """Local data stays out of the copy, so the drill never reads real accounts."""
    out = {"__pycache__", ".venv", ".pytest_cache", "database.local.json"} & set(names)
    return out | ({"db", "memory", "events"} & set(names) if Path(folder).name == "data" else set())


def py(copy, *args):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("SHOPNOVA_DB_CONFIG", None)
    p = subprocess.run([sys.executable, *args], cwd=copy, capture_output=True, text=True, encoding="utf-8", env=env)
    return p.returncode, p.stdout.strip()


def main():
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "copy"
        shutil.copytree(ROOT, copy, ignore=leave_out)
        created = py(copy, "db/setup_db.py")
        kb, away = copy / "data/db/shopnova.db", copy / "data/db/renamed.db"
        before = py(copy, "healthcheck.py"); page_before = py(copy, "-c", PAGE)
        kb.rename(away)
        broken = py(copy, "healthcheck.py"); page_broken = py(copy, "-c", PAGE)
        away.rename(kb)
        after = py(copy, "healthcheck.py"); page_after = py(copy, "-c", PAGE)
        secret = secrets.token_hex(12)
        saved = py(copy, "-c", SAVE, secret); read = py(copy, "-c", READ, secret)
    ok = {"healthy start": created[0] == 0 and before[0] == 0 and page_before[1].startswith("page started"),
          "missing database gives a clear error, not an answer": broken[0] == 1 and "unavailable" in page_broken[1],
          "same request, same output after restore": after == before and page_after == page_before,
          "account and saved note survive a restart": "drill ['Answer in bullet points']" in read[1]}
    steps = [("1. Before: database created, clean start", created, before, page_before), ("2. Database file renamed (simulated fault)", broken, page_broken),
             ("3. File restored, app restarted", after, page_after), ("4. Account and note saved, then read by a new process", saved, read)]
    lines = ["# Recovery log (simulation on a disposable copy)", "",
             f"Run: {datetime.now(timezone.utc).isoformat(timespec='seconds')} · command: `python release/recovery_check.py`", "",
             "| Check | Result |", "|---|---|"] + [f"| {k} | {'PASS' if v else 'FAIL'} |" for k, v in ok.items()]
    for title, *outs in steps:
        lines += ["", f"## {title}", "", "```text"] + [f"exit {code}\n{text}" for code, text in outs] + ["```"]
    (ROOT / "release/recovery_log.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(f"{'PASS' if v else 'FAIL'}  {k}" for k, v in ok.items()))
    return 0 if all(ok.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
