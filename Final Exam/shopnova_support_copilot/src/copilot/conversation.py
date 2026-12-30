"""Conversation state (Chapter 12, §§12.35–12.50).

* bounded recent history (newest first, whole turns only, then back to chronological order);
* query contextualisation: a follow-up such as "What about e-wallet?" is rewritten for retrieval
  using the KB topic of the previous answer, while the ORIGINAL question is kept for the trace;
* a rule-based summary of older turns that only lists topics already cited (it invents nothing).
History is conversation, never evidence: answers are always re-grounded in the KB.
"""
from __future__ import annotations

import re

from .kb_backend import tokenize
from .schemas import ContextualizedQuery, ConversationTurn

FOLLOWUP = re.compile(
    r"\b(that|it|this|those|these|they|them|what about|how about|and for|and if|same|instead|in that case)\b", re.I)


def select_recent_history(turns: list[ConversationTurn], max_turns: int = 6,
                          max_characters: int = 3000) -> list[ConversationTurn]:
    if max_turns <= 0 or max_characters <= 0:
        return []
    chosen, used = [], 0
    for turn in reversed(turns):
        if len(chosen) >= max_turns:
            break
        cost = len(turn.text)
        if used + cost > max_characters:
            continue                       # skip, do not truncate a turn
        chosen.append(turn)
        used += cost
    return list(reversed(chosen))


def is_followup(question: str, max_content_words: int = 6) -> bool:
    """A long question that says "it" ("bought a jacket 10 days ago and wants to return it") names its own topic,
    so only short questions are treated as follow-ups (final exam change)."""
    return bool(FOLLOWUP.search(question)) and len(tokenize(question)) <= max_content_words


def contextualize(question: str, history: list[ConversationTurn], titles: dict[str, str],
                  mode: str = "title") -> ContextualizedQuery:
    """Rewrite a follow-up using the latest answered turn; never invent a topic.

    mode="title"          (v1): follow-up + title of the article that answered the previous turn.
    mode="question+title" (v2): also carries the previous user question, so the intent ("how long",
                                "how much") survives, e.g. "What about express?" after a delivery-time question.
    """
    if not is_followup(question):
        return ContextualizedQuery(question, question, rewritten=False, resolved=True)
    idx = next((i for i in range(len(history) - 1, -1, -1)
                if history[i].role == "assistant" and history[i].topic_ids), None)
    if idx is None:
        return ContextualizedQuery(question, question, rewritten=False, resolved=False)
    topics = list(dict.fromkeys(history[idx].topic_ids))
    context = " ".join(titles.get(t, t) for t in topics)
    if mode == "question+title":
        prev_user = next((history[i].text for i in range(idx - 1, -1, -1) if history[i].role == "user"), "")
        context = f"{prev_user} {context}".strip()
    return ContextualizedQuery(question, f"{question} {context}", rewritten=True, resolved=True,
                               carried_topics=topics)


def summarize_older_turns(all_turns: list[ConversationTurn], recent: list[ConversationTurn],
                          titles: dict[str, str]) -> str:
    recent_ids = {t.turn_id for t in recent}
    older = [t for t in all_turns if t.turn_id not in recent_ids]
    topics = list(dict.fromkeys(tid for t in older for tid in t.topic_ids))
    if not topics:
        return ""
    return "Topics discussed earlier: " + "; ".join(f"{titles.get(t, t)} ({t})" for t in topics)
