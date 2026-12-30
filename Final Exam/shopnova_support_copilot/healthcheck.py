"""Startup / health check:  python healthcheck.py   (exit code 0 = healthy, 1 = not healthy)"""
import logging
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
logging.disable(logging.CRITICAL)
from copilot.database import Database  # noqa: E402
from copilot.factory import build_service, load_config  # noqa: E402
from copilot.kb_backend import load_policies  # noqa: E402
from copilot.memory import JSONMemoryStore  # noqa: E402
from copilot.storage import differences, load_policies_from_db  # noqa: E402

KNOWN = ("Customer wants to return an item", {"days_since_delivery": 10, "item_condition": "unused", "item_type": "regular"})


def main() -> int:
    try:
        db = Database.open()
        rows, _ = load_policies_from_db(db)
        svc = build_service(policies=rows, store=JSONMemoryStore(Path(tempfile.mkdtemp()) / "m.json"))
        changed = differences(rows, load_policies(ROOT / load_config()["kb_path"]))
        if changed:
            raise RuntimeError(f"policies in the database are not the tested ones: {', '.join(changed)}")
        r = svc.ask(KNOWN[0], facts=KNOWN[1])
        if len(svc.policies) != 20 or r.status != "answer" or not r.sources[0].label.startswith("KB-001"):
            raise RuntimeError("the known request did not return the expected policy")
    except Exception as exc:
        print(f"UNHEALTHY: {type(exc).__name__}: {exc}")
        return 1
    print(f"HEALTHY v{load_config()['app_version']} database={db.engine} policies={len(svc.policies)}")
    print(f"known request -> {r.status} | {r.sources[0].label} | {r.answer}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
