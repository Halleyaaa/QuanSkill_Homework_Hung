"""Weekly numbers and alerts:  python monitor.py            exit 0 = no alert, 1 = alert
After a reported draft has been reviewed:  python monitor.py resolve"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from copilot.database import DatabaseError  # noqa: E402
from copilot.monitoring import WINDOW_DAYS, load_events, record, summarize  # noqa: E402

if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["resolve"]):
        raise SystemExit("Usage: python monitor.py [resolve]")
    try:
        if sys.argv[1:] == ["resolve"] and not record("resolved"):
            raise SystemExit("NOT SAVED: the database did not answer")
        s = summarize(load_events())
    except DatabaseError as exc:
        raise SystemExit(f"NO DATA: {exc}")
    print(f"Last {WINDOW_DAYS} days:", ", ".join(f"{k}={v}" for k, v in s.items() if k != "alerts"))
    print("\n".join(f"ALERT: {a}" for a in s["alerts"]) or "OK: no alert")
    raise SystemExit(1 if s["alerts"] else 0)
