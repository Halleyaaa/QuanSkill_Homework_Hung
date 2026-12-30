"""Usage log and alerts. One line per request, without the question, the draft or any customer detail.

The page writes the log. `python monitor.py` reads it and exits with 1 when an alert is active. One draft reported as wrong
is enough for an alert, and the page then shows a warning until someone runs `python monitor.py resolve`.
"""
from __future__ import annotations

import logging
import math
from datetime import datetime, timedelta, timezone

from .database import Database, DatabaseError, utc_text, utc_time

WINDOW_DAYS = 7
MIN_REQUESTS = 20                # below this, a share means little
MAX_NO_EVIDENCE = 0.40
MAX_ERRORS = 0.05
MAX_P95_MS = 1000


def record(event: str, request_id: str = "", *, username: str | None = None, status: str | None = None, review_kind: str | None = None,
           policies: tuple = (), latency_ms: float | None = None) -> bool:
    """Save one event. A logging problem must never stop the agent's work."""
    try:
        Database.open().run("INSERT INTO UsageEvents (event_time, event, request_id, username, status, review_kind, policies, latency_ms) "
                            "VALUES (?,?,?,?,?,?,?,?)",
                            (utc_text(datetime.now(timezone.utc).replace(microsecond=0)), event, request_id, username, status, review_kind,
                             ",".join(policies), latency_ms))
        return True
    except DatabaseError as exc:
        logging.getLogger("shopnova.monitoring").warning("Event not saved: %s", type(exc).__name__)
        return False


def record_request(r, username: str | None = None) -> None:
    record("request", r.request_id, username=username, status=r.status, review_kind=r.review_kind, policies=r.trace.get("topic_ids", []),
           latency_ms=round(1000 * (r.latency_seconds or 0), 2))


def load_events() -> list[dict]:
    """The requests of the last days, and every report however old it is."""
    since = utc_text(datetime.now(timezone.utc) - timedelta(days=WINDOW_DAYS + 1))
    rows = Database.open().query("SELECT * FROM UsageEvents WHERE event <> 'request' OR event_time >= ? ORDER BY event_id", (since,))
    return [{**r, "time": utc_time(r["event_time"])} for r in rows]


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
