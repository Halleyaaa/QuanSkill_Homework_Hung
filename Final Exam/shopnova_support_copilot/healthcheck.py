"""Startup / health check:  python healthcheck.py   (exit code 0 = healthy, 1 = not healthy)"""
import logging
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
logging.disable(logging.CRITICAL)
from copilot.factory import artifact_version, build_service, load_config  # noqa: E402

KNOWN = ("Customer wants to return an item", {"days_since_delivery": 10, "item_condition": "unused", "item_type": "regular"})


def main() -> int:
    try:
        svc = build_service(memory_path=Path(tempfile.mkdtemp()) / "m.json")
        r = svc.ask(KNOWN[0], facts=KNOWN[1])
        if len(svc.policies) != 20 or r.status != "answer" or not r.sources[0].label.startswith("KB-001"):
            raise RuntimeError("the known request did not return the expected policy")
    except Exception as exc:
        print(f"UNHEALTHY: {type(exc).__name__}: {exc}")
        return 1
    print(f"HEALTHY v{load_config()['app_version']} artifact={artifact_version()} policies={len(svc.policies)}")
    print(f"known request -> {r.status} | {r.sources[0].label} | {r.answer}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
