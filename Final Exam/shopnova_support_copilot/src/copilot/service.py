"""Application layer (Chapter 11 §§11.53–11.78) with controlled memory (Chapter 12 §§12.61–12.70).

ask() = validate → contextualise follow-up → read scoped memory → call backend → map to one of
five product outcomes (answer / review / abstain / invalid / error). The UI never talks to the backend directly.
Memory changes FORMAT (agent preference) and adds clearly labelled NOTES (ticket context);
facts in the answer come only from approved KB evidence.
Final exam (C1): after retrieval, policy_checks.py decides whether a draft is allowed for the case, needs a fact, or
needs a person. The app only drafts. It never sends a message or issues a refund.
"""
from __future__ import annotations

import logging
import re
import time
from uuid import uuid4

from .conversation import contextualize, select_recent_history, summarize_older_turns
from .memory import CARD, SECRET_VALUE, MemoryRetriever, select_within_budget
from .policy_checks import case_policies, check_policy, clean_form
from .schemas import AppResponse, AppSource, ContextualizedQuery, ConversationTurn, RAGRequest, clean_text

logger = logging.getLogger("shopnova.copilot")

NOTE_LABEL = {
    "troubleshooting_attempt": "Already tried on this ticket",
    "user_claim": "Unverified (ticket memory)",
    "decision": "Ticket decision",
}


class SupportAppService:
    def __init__(self, rag_service, *, memory_retriever: MemoryRetriever | None = None,
                 article_catalog: dict[str, str] | None = None, max_question_characters: int = 2000,
                 contextualizer_mode: str = "title", policies: dict[str, dict] | None = None):
        self.rag_service = rag_service
        self.contextualizer_mode = contextualizer_mode
        self.policies = dict(policies or {})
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
        return self._refuse_secret(cleaned)

    @staticmethod
    def _refuse_secret(text: str) -> str | None:
        if CARD.search(text) or SECRET_VALUE.search(text):
            return ("Please remove the card number, password or one-time code. Agents must never collect them "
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
            ticket_id: str | None = None, memory_enabled: bool = True, facts: dict | None = None, typed: str | None = None) -> AppResponse:
        """`typed` is what the agent wrote, when `question` is its English form. Both are checked, because a translation can hide a secret."""
        request_id = "req_" + uuid4().hex[:12]
        question = clean_text(question)
        error = self.validate_question(question if typed is None else clean_text(typed)) or self._refuse_secret(question)
        if error:
            return AppResponse("invalid", request_id, message=error)
        if article_id is not None and article_id not in self.article_catalog:
            return AppResponse("invalid", request_id, message="The selected article is not available.")
        try:
            facts = clean_form(facts)
        except ValueError as exc:
            return AppResponse("invalid", request_id, message=f"Please check the case facts: {exc}.")

        started = time.perf_counter()
        history = history or []
        recent = select_recent_history(history)
        cq = contextualize(question.strip(), recent, self.article_catalog, self.contextualizer_mode)
        # a resolved follow-up keeps its carried topic ("Can they return it?" after gift cards)
        case_text = cq.retrieval_question
        applicable = case_policies(self.policies, case_text, facts)
        if applicable and article_id is not None:
            applicable = [p for p in applicable if p == article_id]
        if applicable and not cq.resolved:              # the question names its own case, so no earlier topic is needed
            cq = ContextualizedQuery(question.strip(), question.strip(), rewritten=False, resolved=True)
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

        try:
            # scoped memory: identity and ticket come from trusted configuration, never from the chat text
            selected = []
            if memory_enabled and self.memory_retriever is not None:
                scopes = [("agent", agent_id)] + ([("ticket", ticket_id)] if ticket_id else [])
                ranked, candidates = self.memory_retriever.retrieve(cq.retrieval_question, scopes)
                selected = select_within_budget(ranked)
                trace.update(memory_candidate_ids=candidates, memory_ids=[s.memory.memory_id for s in selected],
                             memory_scores={s.memory.memory_id: round(s.score, 3) for s in selected})

            rag = self.rag_service.ask(RAGRequest(cq.retrieval_question, article_id))
            if not rag.success or rag.response is None:
                logger.warning("request_id=%s backend unsuccessful/incomplete", request_id)
                return result("error", message="The copilot could not produce a validated result.")
            trace["rag_chunk_ids"] = [f"{s.article_id}_p{s.paragraph}" for s in rag.sources]
            trace["rag_scores"] = [s.score for s in rag.sources]
            if rag.error:
                trace["backend_note"] = rag.error
            # A question about one case goes to the policy whose conditions apply. If several do, the best match wins.
            case_id = max(applicable, key=lambda p: self.rag_service.score(case_text, p)[0][0], default=None)
            if case_id is None and not rag.response.answerable:
                return result("abstain", message="I could not find enough evidence in the approved knowledge base. "
                                                 "Please escalate or rephrase.")
            prefs = [s.memory.text for s in selected if s.memory.memory_type == "preference"]
            notes = [f"{NOTE_LABEL[s.memory.memory_type]}: {s.memory.text}" for s in selected
                     if s.memory.memory_type in NOTE_LABEL]
            sentences, rag_sources = rag.response.sentences, rag.sources
            policy = self.policies.get(case_id or rag_sources[0].article_id, {})
            outcome = check_policy(policy, case_text, facts) if case_id else None
            checks = outcome.checks if outcome else []
            if outcome:                                            # one case: cite only the policy that was checked
                sentences, src = self.rag_service.draft_for(policy["kb_id"], case_text,
                                                            [c["text"] for c in checks])
                rag_sources = [src]
                trace.update(policy_check=outcome.kind, action=outcome.action, applicable_policies=applicable,
                             rag_chunk_ids=[f"{src.article_id}_p{src.paragraph}"], rag_scores=[src.score])
            sources = [AppSource(s.citation, f"{s.article_id} · {s.article_title} · ¶{s.paragraph} · v{s.version}",
                                 s.score) for s in rag_sources]
            trace["topic_ids"] = list(dict.fromkeys(s.article_id for s in rag_sources))
            trace["applied_preferences"] = prefs
            exceptions = list(policy.get("exceptions", []))
            if outcome and outcome.kind != "eligible":
                return result("review", message=outcome.message, review_kind=outcome.kind, checks=checks,
                              sources=sources, notes=notes, exceptions=exceptions)
            return result("answer", answer=self._format(sentences, prefs), sources=sources, notes=notes,
                          message=outcome.message if outcome else None, checks=checks, exceptions=exceptions)
        except Exception as exc:                                   # safe message, sanitised log
            logger.warning("request_id=%s exception_type=%s", request_id, type(exc).__name__)
            return result("error", message="The copilot could not complete this request.")
