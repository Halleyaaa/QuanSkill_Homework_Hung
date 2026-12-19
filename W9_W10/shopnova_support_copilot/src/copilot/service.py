"""Application layer (Chapter 11 §§11.53–11.78) with controlled memory (Chapter 12 §§12.61–12.70).

ask() = validate → contextualise follow-up → read scoped memory → call backend → map to one of
four product outcomes (answer / abstain / invalid / error). The UI never talks to the backend directly.
Memory changes FORMAT (agent preference) and adds clearly labelled NOTES (ticket context);
facts in the answer come only from approved KB evidence.
"""
from __future__ import annotations

import logging
import re
import time
from uuid import uuid4

from .conversation import contextualize, select_recent_history, summarize_older_turns
from .memory import MemoryRetriever, select_within_budget
from .schemas import AppResponse, AppSource, ConversationTurn, RAGRequest

logger = logging.getLogger("shopnova.copilot")
CARD_IN_QUESTION = re.compile(r"\b(?:\d[ -]?){13,19}\b")
OTP_IN_QUESTION = re.compile(r"\b(otp|one-time code|cvv)\b\D{0,12}\d{3,8}\b", re.I)

NOTE_LABEL = {
    "troubleshooting_attempt": "Already tried on this ticket",
    "user_claim": "Unverified (ticket memory)",
    "decision": "Ticket decision",
}


class SupportAppService:
    def __init__(self, rag_service, *, memory_retriever: MemoryRetriever | None = None,
                 article_catalog: dict[str, str] | None = None, max_question_characters: int = 2000,
                 contextualizer_mode: str = "title"):
        self.rag_service = rag_service
        self.contextualizer_mode = contextualizer_mode
        self.memory_retriever = memory_retriever
        self.article_catalog = dict(article_catalog or {})
        self.max_question_characters = max_question_characters

    # ------------------------------------------------------------------ validation (no backend call)
    def validate_question(self, question: str) -> str | None:
        cleaned = question.strip()
        if not cleaned:
            return "Please enter a question."
        if len(cleaned) > self.max_question_characters:
            return "The question is too long for this application."
        if CARD_IN_QUESTION.search(cleaned) or OTP_IN_QUESTION.search(cleaned):
            return ("Please remove the card number or one-time code. Agents must never collect them "
                    "(KB-006, KB-007); the copilot does not process them.")
        return None

    # ------------------------------------------------------------------ formatting from preferences
    @staticmethod
    def _format(sentences: list[str], preferences: list[str]) -> str:
        prefs = " ".join(preferences).lower()
        if "bullet" in prefs:
            body = "\n".join(f"- {s}" for s in sentences)
        else:
            body = " ".join(sentences)
        if "draft" in prefs or "customer-ready" in prefs:
            plain = " ".join(re.sub(r"\s*\[S\d+\]", "", s) for s in sentences)
            body += ("\n\n**Customer-ready draft (review before sending):**\n\n"
                     f"> Hello, thank you for contacting ShopNova. {plain} Kind regards, ShopNova Support")
        return body

    # ------------------------------------------------------------------ main entry point
    def ask(self, question: str, *, article_id: str | None = None,
            history: list[ConversationTurn] | None = None, agent_id: str = "agent_demo",
            ticket_id: str | None = None, memory_enabled: bool = True) -> AppResponse:
        request_id = "req_" + uuid4().hex[:12]
        error = self.validate_question(question)
        if error:
            return AppResponse("invalid", request_id, message=error)
        if article_id is not None and article_id not in self.article_catalog:
            return AppResponse("invalid", request_id, message="The selected article is not available.")

        started = time.perf_counter()
        history = history or []
        recent = select_recent_history(history)
        cq = contextualize(question.strip(), recent, self.article_catalog, self.contextualizer_mode)
        trace = {"request_id": request_id, "original_question": cq.original_question,
                 "retrieval_question": cq.retrieval_question, "rewritten": cq.rewritten,
                 "carried_topics": cq.carried_topics, "history_turn_ids": [t.turn_id for t in recent],
                 "older_summary": summarize_older_turns(history, recent, self.article_catalog),
                 "memory_enabled": memory_enabled}

        def result(status, **kwargs):
            r = AppResponse(status, request_id, trace=trace, latency_seconds=time.perf_counter() - started, **kwargs)
            trace["latency_seconds"] = round(r.latency_seconds, 6)
            # privacy-aware log: no raw question text
            logger.info("request_id=%s status=%s latency=%.6f sources=%d memories=%d", request_id, status,
                        r.latency_seconds, len(r.sources), len(trace.get("memory_ids", [])))
            return r

        if not cq.resolved:
            return result("abstain", message="This looks like a follow-up, but there is no earlier topic in this "
                                             "conversation. Please name the topic (e.g. refund, delivery).")

        # scoped memory: identity and ticket come from trusted configuration, never from the chat text
        selected = []
        if memory_enabled and self.memory_retriever is not None:
            scopes = [("agent", agent_id)] + ([("ticket", ticket_id)] if ticket_id else [])
            ranked, candidates = self.memory_retriever.retrieve(cq.retrieval_question, scopes)
            selected = select_within_budget(ranked)
            trace.update(memory_candidate_ids=candidates, memory_ids=[s.memory.memory_id for s in selected],
                         memory_scores={s.memory.memory_id: round(s.score, 3) for s in selected})

        try:
            rag = self.rag_service.ask(RAGRequest(cq.retrieval_question, article_id))
            if not rag.success or rag.response is None:
                logger.warning("request_id=%s backend unsuccessful/incomplete", request_id)
                return result("error", message="The copilot could not produce a validated result.")
            trace["rag_chunk_ids"] = [f"{s.article_id}_p{s.paragraph}" for s in rag.sources]
            trace["rag_scores"] = [s.score for s in rag.sources]
            if rag.error:
                trace["backend_note"] = rag.error
            if not rag.response.answerable:
                return result("abstain", message="I could not find enough evidence in the approved knowledge base. "
                                                 "Please escalate or rephrase.")
            prefs = [s.memory.text for s in selected if s.memory.memory_type == "preference"]
            notes = [f"{NOTE_LABEL[s.memory.memory_type]}: {s.memory.text}" for s in selected
                     if s.memory.memory_type in NOTE_LABEL]
            sources = [AppSource(s.citation, f"{s.article_id} · {s.article_title} · ¶{s.paragraph} · v{s.version}",
                                 s.score) for s in rag.sources]
            trace["topic_ids"] = list(dict.fromkeys(s.article_id for s in rag.sources))
            trace["applied_preferences"] = prefs
            return result("answer", answer=self._format(rag.response.sentences, prefs), sources=sources, notes=notes)
        except Exception as exc:                                   # safe message, sanitised log
            logger.warning("request_id=%s exception_type=%s", request_id, type(exc).__name__)
            return result("error", message="The copilot could not complete this request.")
