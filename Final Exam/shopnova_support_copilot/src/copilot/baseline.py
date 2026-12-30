"""Baseline for project C1: return the policy with the most shared keywords, or send the question to review.

It sees the same question and form facts as the candidate, but like a plain FAQ search it cannot use the facts.
Ties are resolved by policy ID. The reply is the whole policy text, so it gets credit whenever it finds the right policy.
"""
from __future__ import annotations

from uuid import uuid4

from .kb_backend import tokenize
from .schemas import AppResponse, AppSource


class KeywordBaseline:
    def __init__(self, policies: list[dict]):
        self.policies = sorted(policies, key=lambda p: p["kb_id"])
        self.words = [set(tokenize(f"{p['title']}. {p['body']}")) for p in self.policies]

    def ask(self, question: str, *, facts: dict | None = None, **_) -> AppResponse:
        request_id = "req_" + uuid4().hex[:12]
        q = set(tokenize(question))
        overlap = [len(q & w) for w in self.words]
        best = max(range(len(overlap)), key=lambda i: (overlap[i], -i))
        if overlap[best] == 0:
            return AppResponse("review", request_id, message="No policy shares a keyword with this question.",
                               review_kind="escalate")
        p = self.policies[best]
        return AppResponse("answer", request_id, answer=p["body"].replace("\n\n", " ") + " [S1]",
                           sources=[AppSource("S1", f"{p['kb_id']} · {p['title']} · v{p['version']}", float(overlap[best]))],
                           trace={"topic_ids": [p["kb_id"]], "shared_keywords": sorted(q & self.words[best])})
