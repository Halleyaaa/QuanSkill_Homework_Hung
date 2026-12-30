"""Persistent, scoped memory (Chapter 12, §§12.51–12.64, 12.71–12.78).

Scopes for the Customer Support track:
  * ("agent",  <agent_id>)  — e.g. the agent's answer-format preference;
  * ("ticket", <ticket_id>) — e.g. troubleshooting the customer already tried, customer claims, decisions.
The scope comes from the signed-in identity and the selected ticket (trusted configuration),
never from chat text. Writes are explicit (a Save button) and pass a conservative policy first.
"""
from __future__ import annotations

import json
import math
import os
import re
import tempfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from .schemas import MemoryRecord, MemoryWriteDecision, clean_text, validate_memory_text

# ------------------------------------------------------------------ JSON store (single writer, teaching)
TIME_KEYS = ("created_at", "updated_at", "expires_at")


def encode_record(m: MemoryRecord) -> dict:
    d = asdict(m)
    for k in TIME_KEYS:
        if d[k] is not None:
            d[k] = d[k].isoformat()
    return d


def decode_record(d: dict) -> MemoryRecord:
    d = dict(d)
    for k in TIME_KEYS:
        if d.get(k):
            d[k] = datetime.fromisoformat(d[k])
    return MemoryRecord(**d)


class JSONMemoryStore:
    """Inspectable JSON file; atomic replace on every write. Not a multi-tenant production database."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write([])

    def _read(self) -> list[MemoryRecord]:
        return [decode_record(d) for d in json.loads(self.path.read_text(encoding="utf-8"))]

    def _write(self, records: list[MemoryRecord]) -> None:
        temp = None
        try:
            with tempfile.NamedTemporaryFile("w", dir=self.path.parent, delete=False, encoding="utf-8") as f:
                temp = Path(f.name)
                json.dump([encode_record(m) for m in records], f, indent=2, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp, self.path)
        finally:
            if temp and temp.exists():
                temp.unlink()

    def add(self, memory: MemoryRecord) -> MemoryRecord:
        records = self._read()
        if any(m.memory_id == memory.memory_id for m in records):
            raise ValueError("Duplicate memory ID")
        self._write(records + [memory])
        return memory

    def get(self, memory_id: str) -> MemoryRecord | None:
        return next((m for m in self._read() if m.memory_id == memory_id), None)

    def list_for_scope(self, scope_type: str, scope_id: str, active_only: bool = True) -> list[MemoryRecord]:
        return [m for m in self._read()
                if (m.scope_type, m.scope_id) == (scope_type, scope_id) and (m.active or not active_only)]

    def update(self, memory: MemoryRecord) -> MemoryRecord:
        records = self._read()
        if not any(m.memory_id == memory.memory_id for m in records):
            raise KeyError(memory.memory_id)
        self._write([memory if m.memory_id == memory.memory_id else m for m in records])
        return memory

    def delete(self, memory_id: str) -> bool:
        records = self._read()
        kept = [m for m in records if m.memory_id != memory_id]
        if len(kept) == len(records):
            return False
        self._write(kept)
        return True


# ------------------------------------------------------------------ conservative write policy
CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b|"                                      # or in groups, whatever stands between them
                  r"(?<!\d)(?:(?:\d{4}[\W_]{1,3}){3}\d{1,7}|\d{4}[\W_]{1,3}\d{6}[\W_]{1,3}\d{5})(?!\d)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"(?:\+?84|0)\d{9,10}\b|"
                   r"(?<!\d)(?:\+?84[\s.-]?(?:\(?0\)?)?|\(?0)\d{2,3}\)?[\s.-]?\d{3}[\s.-]?\d{3,4}(?!\d)")
NATIONAL_ID = re.compile(r"(?<!\d)0\d{11}(?!\d)")
_SECRET_NAME = r"(?:password|passcode|otp|one-time code|cvv|mật khẩu|mat khau|mã xác nhận|mã xác minh|ma xac nhan|ma xac minh)"
SECRET = re.compile(rf"\b(?:{_SECRET_NAME}|pin)\s*(?:\b(?:is|là|la)\b|:|=)|"                  # "password is ...", "mật khẩu là ..."
                    rf"\b{_SECRET_NAME}\s+(?=\S*\d)\S{{4,}}|\bpin\s+\d{{4,6}}\b(?!\s*mah)", re.I)   # "password hunter2"
# In a question, "the password is wrong" is normal, so the value itself must look like a secret.
SECRET_VALUE = re.compile(rf"\b{_SECRET_NAME}\s*(?:(?:\b(?:is|là|la)\b|:|=)\s*)?(?=\S*\d)[^\s,;]{{3,}}|"
                          r"\b(?:otp|one-time code|cvv)\b\D{0,12}\d{3,8}\b|\b(?:otp|one-time code)\b\D{0,40}\b\d{6}\b|"
                          r"\b\d{6}\b\D{0,40}\b(?:otp|one-time code)\b", re.I)


def find_sensitive(text: str) -> str | None:
    """Very small detector for the support domain. It is a guard rail, not a complete PII scanner."""
    text = clean_text(text)
    if CARD.search(text):
        return "payment card number"
    if NATIONAL_ID.search(text):
        return "national ID number"
    if EMAIL.search(text):
        return "email address"
    if PHONE.search(text):
        return "phone number"
    if SECRET.search(text):
        return "credential or one-time code"
    return None


def write_policy(text: str, memory_type: str, *, explicit: bool = False,
                 temporary: bool = False) -> MemoryWriteDecision:
    kind = find_sensitive(text)
    if kind:
        return MemoryWriteDecision("ignore", None, None, f"Not saved: contains a {kind}")
    if temporary:
        return MemoryWriteDecision("session_only", None, None, "Current conversation only; not persisted")
    if not explicit:
        return MemoryWriteDecision("ignore", None, None, "No explicit save action")
    cleaned = validate_memory_text(text)
    if memory_type == "user_claim" and not cleaned.lower().startswith("customer claims:"):
        cleaned = validate_memory_text("Customer claims: " + cleaned)     # keep attribution, not a fact
    return MemoryWriteDecision("store", memory_type, cleaned, "Explicit save by the agent")


def save_explicit_memory(store: JSONMemoryStore, decision: MemoryWriteDecision, scope_type: str,
                         scope_id: str, **kwargs) -> MemoryRecord | None:
    if decision.action != "store":
        return None
    return store.add(MemoryRecord(decision.memory_type, decision.memory_text, scope_type, scope_id, **kwargs))


# ------------------------------------------------------------------ scoped retrieval
GENERIC = {"customer", "agent", "the", "a", "an", "to", "and", "or", "of", "is", "it", "on", "for", "in", "with"}


def memory_terms(text: str) -> set[str]:
    toks = {t[:-1] if len(t) > 3 and t.endswith("s") and not t.endswith("ss") else t
            for t in re.findall(r"[a-z0-9]+", text.lower())}
    return toks - GENERIC


def lexical_relevance(query: str, text: str) -> float:
    q, m = memory_terms(query), memory_terms(text)
    return len(q & m) / len(q | m) if q and m else 0.0


def recency_score(created_at: datetime, now: datetime, half_life_days: float = 14) -> float:
    if half_life_days <= 0:
        raise ValueError("Positive half-life required")
    age = max(0.0, (now - created_at).total_seconds() / 86400)
    return math.exp(-math.log(2) * age / half_life_days)


def combined_score(r: float, c: float, i: float, weights=(0.6, 0.2, 0.2)) -> float:
    if len(weights) != 3 or min(weights) < 0 or not math.isclose(sum(weights), 1):
        raise ValueError("Invalid weights")
    return sum(w * v for w, v in zip(weights, (r, c, i)))


@dataclass
class ScoredMemory:
    memory: MemoryRecord
    relevance: float
    recency: float
    importance: float
    score: float


class MemoryRetriever:
    """Scope first, then validity (active, not expired), then score. Preferences are style rules for the
    signed-in agent, so they are kept whenever they are in scope; other types need lexical relevance."""

    def __init__(self, store: JSONMemoryStore, weights=(0.6, 0.2, 0.2), half_life_days: float = 14):
        combined_score(0, 0, 0, weights)
        self.store, self.weights, self.half_life_days = store, weights, half_life_days

    def retrieve(self, query: str, scopes: list[tuple[str, str]], *, top_k: int = 5,
                 min_relevance: float = 0.05, now: datetime | None = None):
        now = now or datetime.now(timezone.utc)
        if top_k <= 0:
            return [], []
        candidates = {}
        for scope_type, scope_id in scopes:
            for m in self.store.list_for_scope(scope_type, scope_id):
                if m.active and (m.expires_at is None or now < m.expires_at):
                    candidates[m.memory_id] = m
        scored = []
        for m in candidates.values():
            r = lexical_relevance(query, m.text)
            c = recency_score(m.created_at, now, self.half_life_days)
            if m.memory_type != "preference" and r < min_relevance:
                continue
            scored.append(ScoredMemory(m, r, c, m.importance, combined_score(r, c, m.importance, self.weights)))
        ranked = sorted(scored, key=lambda x: (-x.score, x.memory.memory_id))[:top_k]
        return ranked, list(candidates)


def select_within_budget(items: list[ScoredMemory], max_characters: int = 800) -> list[ScoredMemory]:
    used, chosen = 0, []
    for item in items:
        n = len(item.memory.text)
        if used + n > max_characters:
            continue
        chosen.append(item)
        used += n
    return chosen
