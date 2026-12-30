"""Data contracts for the ShopNova Support Copilot.

Chapter 11 (Week 9): backend request/result contract and the four product outcomes.
Chapter 12 (Week 10): conversation turns and persistent memory records.

The book uses Pydantic; like the course notebooks, this project uses standard-library
dataclasses with explicit runtime checks so it runs with no extra dependency.
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def clean_text(text: str) -> str:
    """Drop characters nobody can see (control, zero-width, text direction), which could hide a card number or reverse a line."""
    return "".join(c for c in str(text) if c in "\n\t" or unicodedata.category(c) not in {"Cc", "Cf", "Cs"})


# ---------------------------------------------------------------- backend contract (Ch11)
@dataclass
class RAGRequest:
    question: str                      # the (possibly rewritten) retrieval question
    article_id: str | None = None      # optional scope chosen by the agent


@dataclass
class RAGSource:
    citation: str                      # e.g. "S1"
    article_id: str                    # e.g. "KB-002"
    article_title: str
    paragraph: int                     # 1-based paragraph number inside the article
    version: str
    score: float | None = None         # TF-IDF cosine, NOT a probability of correctness


@dataclass
class RAGAnswer:
    answerable: bool
    sentences: list[str] = field(default_factory=list)   # extractive evidence sentences, already cited


@dataclass
class RAGResult:
    success: bool
    response: RAGAnswer | None = None
    sources: list[RAGSource] = field(default_factory=list)
    error: str | None = None


# ---------------------------------------------------------------- product contract (Ch11)
STATUSES = {"answer", "review", "abstain", "invalid", "error"}   # "review" was added for the final exam (C1)


@dataclass
class AppSource:
    citation: str
    label: str                         # "KB-002 · Refund timeline · ¶1 · v2.4"
    score: float | None = None


@dataclass
class AppResponse:
    status: Literal["answer", "review", "abstain", "invalid", "error"]
    request_id: str
    answer: str | None = None
    message: str | None = None
    sources: list[AppSource] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)       # e.g. "Already tried on this ticket: ..."
    trace: dict = field(default_factory=dict)
    latency_seconds: float | None = None
    review_kind: str | None = None                       # clarify | decision | escalate
    checks: list[dict] = field(default_factory=list)     # one row per policy condition
    exceptions: list[str] = field(default_factory=list)  # exceptions of the cited policy, for the agent to check

    def __post_init__(self):
        if self.status not in STATUSES:
            raise ValueError("Unknown product status")


# ---------------------------------------------------------------- conversation (Ch12)
@dataclass
class ConversationTurn:
    role: str
    text: str
    source_ids: list[str] = field(default_factory=list)  # chunk IDs that supported an assistant turn
    topic_ids: list[str] = field(default_factory=list)   # KB article IDs the turn was about
    turn_id: str = field(default_factory=lambda: "turn_" + uuid4().hex[:10])
    created_at: datetime = field(default_factory=utc_now)

    def __post_init__(self):
        if self.role not in {"user", "assistant"} or not self.text.strip():
            raise ValueError("Invalid conversation turn")


@dataclass
class ContextualizedQuery:
    original_question: str
    retrieval_question: str
    rewritten: bool
    resolved: bool
    carried_topics: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- persistent memory (Ch12)
MEMORY_TYPES = {"preference", "troubleshooting_attempt", "decision", "user_claim"}
SCOPE_TYPES = {"agent", "ticket"}


def validate_memory_text(text: str, max_characters: int = 300) -> str:
    """Collapse whitespace so a record cannot start a fake prompt heading line, and cap length."""
    cleaned = " ".join(clean_text(text).split())
    if not cleaned or len(cleaned) > max_characters:
        raise ValueError("Invalid memory length")
    return cleaned


@dataclass
class MemoryRecord:
    memory_type: str
    text: str
    scope_type: str
    scope_id: str
    source_turn_ids: list[str] = field(default_factory=list)
    importance: float = 0.5
    active: bool = True
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)
    expires_at: datetime | None = None
    memory_id: str = field(default_factory=lambda: "mem_" + uuid4().hex[:10])

    def __post_init__(self):
        self.text = validate_memory_text(self.text)
        if self.memory_type not in MEMORY_TYPES:
            raise ValueError("Invalid memory type")
        if self.scope_type not in SCOPE_TYPES or not self.scope_id:
            raise ValueError("Invalid scope")
        if not 0 <= self.importance <= 1:
            raise ValueError("Invalid importance")
        for t in (self.created_at, self.updated_at, self.expires_at):
            if t is not None and (t.tzinfo is None or t.utcoffset() is None):
                raise ValueError("Use timezone-aware times")


@dataclass
class MemoryWriteDecision:
    action: Literal["store", "session_only", "ignore"]
    memory_type: str | None
    memory_text: str | None
    reason: str
