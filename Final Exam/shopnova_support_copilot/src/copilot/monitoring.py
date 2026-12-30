"""Usage log and alerts. One line per request, without the question, the draft or any customer detail.

The page writes the log. `python monitor.py` reads it and exits with 1 when an alert is active. One draft reported as wrong
is enough for an alert, and the page then shows a warning until someone runs `python monitor.py resolve`.
"""
from __future__ import annotations

import json
import logging
import math
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "data" / "events" / "events.jsonl"
WINDOW_DAYS = 7
MIN_REQUESTS = 20                # below this, a share means little
MAX_NO_EVIDENCE = 0.40
MAX_ERRORS = 0.05
MAX_P95_MS = 1000


def events_path() -> Path:
    return Path(os.environ.get("SHOPNOVA_EVENTS_PATH") or DEFAULT_PATH)


def record(event: str, request_id: str = "", **fields) -> None:
    """Append one event. A logging problem must never stop the agent's work."""
    try:
        path = events_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        row = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "event": event, "request_id": request_id, **fields}
        with open(path, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(row) + "\n")
    except OSError as exc:
        logging.getLogger("shopnova.monitoring").warning("Event not saved: %s", type(exc).__name__)


def record_request(r) -> None:
    record("request", r.request_id, status=r.status, review_kind=r.review_kind, policies=r.trace.get("topic_ids", []),
           latency_ms=round(1000 * (r.latency_seconds or 0), 2))


def load_events() -> list[dict]:
    rows = []
    try:
        for line in events_path().read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
                row["time"] = datetime.fromisoformat(row["time"])
                rows.append(row)
            except (ValueError, KeyError, TypeError):
                continue                                # one damaged line must not hide the others
    except OSError:
        pass
    return rows


def open_reports(events: list[dict]) -> list[str]:
    """Request IDs of drafts reported as wrong since the last `resolve`, however old they are."""
    ids: list[str] = []
    for e in events:
        if e["event"] == "resolved":
            ids = []
        elif e["event"] == "wrong_draft" and e.get("request_id") not in ids:
            ids.append(e.get("request_id"))
    return ids


def summarize(events: list[dict], now: datetime | None = None) -> dict:
    since = (now or datetime.now(timezone.utc)) - timedelta(days=WINDOW_DAYS)
    req = [e for e in events if e["event"] == "request" and e["time"] >= since]
    n = len(req)
    count = lambda status: sum(e.get("status") == status for e in req)
    ms = sorted(e.get("latency_ms", 0) for e in req)
    s = {"requests": n, "drafts": count("answer"), "review": count("review"), "no_evidence": count("abstain"),
         "invalid": count("invalid"), "errors": count("error"), "p95_ms": ms[math.ceil(0.95 * n) - 1] if n else None,
         "wrong_drafts_open": open_reports(events)}
    alerts = []
    if s["wrong_drafts_open"]:
        alerts.append(f"STOP THE PILOT: {len(s['wrong_drafts_open'])} draft(s) reported as wrong")
    if n >= MIN_REQUESTS:
        if s["no_evidence"] / n > MAX_NO_EVIDENCE:
            alerts.append(f"No matching policy in {s['no_evidence']}/{n} requests (limit {MAX_NO_EVIDENCE:.0%})")
        if s["errors"] / n > MAX_ERRORS:
            alerts.append(f"Errors in {s['errors']}/{n} requests (limit {MAX_ERRORS:.0%})")
        if s["p95_ms"] > MAX_P95_MS:
            alerts.append(f"p95 time {s['p95_ms']} ms (limit {MAX_P95_MS} ms)")
    s["alerts"] = alerts
    return s
