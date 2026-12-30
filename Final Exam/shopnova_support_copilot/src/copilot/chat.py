"""Chatbot helpers: join a short reply with the question before it, and read the ready-made questions.

The chat uses the same service as the Question page. It only decides which question and which details to send.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .policy_checks import case_policies, extract_facts

GOLDEN = Path(__file__).resolve().parents[2] / "data" / "golden_chat.json"
SHORT_TIME = re.compile(r"\d{1,4}\s+(day|week|month)s?", re.I)
EVENT_WORD = {"days_since_delivery": "received", "days_since_purchase": "bought"}


def reply_details(text: str, missing: set[str]) -> dict:
    """Details in a short reply such as "10 days, unused, regular item". Only the details the app asked for count."""
    facts = extract_facts(text)
    for name, word in EVENT_WORD.items():
        if name in missing and name not in facts:
            # "10 days" is taken as "received 10 days ago" only when it stands alone, so "over 30 days" is not misread
            parts = [f"{word} {p.strip()} ago" for p in re.split(r"[,.;](?!\d)", text) if SHORT_TIME.fullmatch(p.strip())]
            for candidate in [f"{word} {text}", *parts]:
                if name in (found := extract_facts(candidate)):
                    facts[name] = found[name]
                    break
    return {k: v for k, v in facts.items() if k in missing}


def next_request(text: str, pending: dict | None, policies: dict[str, dict]) -> tuple[str, dict]:
    """(question, details) for the service. `pending` is the question that still misses details, if there is one."""
    if pending and not case_policies(policies, text):   # a message with its own request starts a new question
        details = reply_details(text, set(pending["missing"]))
        if details:
            return pending["question"], {**pending["facts"], **details}
    return text, {}


def pending_from(r, facts: dict) -> dict | None:
    if r.review_kind != "clarify":
        return None
    return {"question": r.trace["retrieval_question"], "facts": {k: v for k, v in facts.items() if v is not None},
            "missing": [c["fact"] for c in r.checks if c["state"] == "missing"]}


def load_golden(path: Path = GOLDEN) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
