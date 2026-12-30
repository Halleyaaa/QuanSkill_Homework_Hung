"""Local recovery drill (a SIMULATION on a disposable copy; the real project is not touched).

  python release/recovery_check.py      writes release/recovery_log.md
1 healthy start -> 2 policy file missing -> 3 file restored -> 4 a saved memory survives a restart
"""
import os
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
SAVE = ("import sys; sys.path.insert(0, 'src')\nfrom copilot.factory import build_service\n"
        "from copilot.memory import save_explicit_memory, write_policy\n"
        "s = build_service().memory_store\n"
        "save_explicit_memory(s, write_policy('Answer in bullet points', 'preference', explicit=True), 'agent', 'agent_hung')\n"
        "print('saved 1 preference')")
READ = ("import sys; sys.path.insert(0, 'src')\nfrom copilot.factory import build_service\n"
        "print('after restart:', [m.text for m in build_service().memory_store.list_for_scope('agent', 'agent_hung')])")


def py(copy, *args):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
    p = subprocess.run([sys.executable, *args], cwd=copy, capture_output=True, text=True, encoding="utf-8", env=env)
    return p.returncode, p.stdout.strip()


def main():
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "copy"
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns("__pycache__", ".venv", ".pytest_cache", "memory"))
        kb, away = copy / "data/knowledge_articles.jsonl", copy / "data/renamed.jsonl"
        before = py(copy, "healthcheck.py"); page_before = py(copy, "-c", PAGE)
        kb.rename(away)
        broken = py(copy, "healthcheck.py"); page_broken = py(copy, "-c", PAGE)
        away.rename(kb)
        after = py(copy, "healthcheck.py"); page_after = py(copy, "-c", PAGE)
        saved = py(copy, "-c", SAVE); read = py(copy, "-c", READ)
    ok = {"healthy start": before[0] == 0 and page_before[1].startswith("page started"),
          "missing file gives a clear error, not an answer": broken[0] == 1 and "unavailable" in page_broken[1],
          "same request, same output after restore": after == before and page_after == page_before,
          "saved memory survives a restart": "Answer in bullet points" in read[1]}
    steps = [("1. Before: clean start", before, page_before), ("2. Policy file renamed (simulated fault)", broken, page_broken),
             ("3. File restored, app restarted", after, page_after), ("4. Memory saved, then read by a new process", saved, read)]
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
