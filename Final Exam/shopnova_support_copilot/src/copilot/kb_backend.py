"""Intelligence layer: retrieval-grounded answers from the ShopNova knowledge base.

This is a small, deterministic stand-in for the Week 8 RAG service:
  * evidence units = paragraphs of the 20 approved policies (9 from my W2 pipeline, 11 new);
  * retriever     = TF-IDF (word 1-2 grams) + cosine similarity;
  * "generator"   = EXTRACTIVE: it returns the best-matching approved sentences with citations.
No LLM writes text here, so every sentence shown to the agent is copied from an approved article.
An abstention threshold (tuned on a dev question set, see eval/) refuses out-of-scope questions.

The class exposes the same request/result boundary as the Chapter 11 backend, so a neural
retriever (W6, MiniLM) or a real generator can replace it without touching the UI.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer

from .schemas import RAGAnswer, RAGRequest, RAGResult, RAGSource

# Keep negations: dropping them reverses policies ("never ask for card numbers"), see my Ch7 notebook.
NEGATIONS = {"no", "not", "never", "cannot", "none", "nor", "without"}
STOP = frozenset(ENGLISH_STOP_WORDS - NEGATIONS)
# Equivalent terms, chosen from DEV misses only (final exam). Applied to the question and to the policies.
SYNONYMS = {"broken": "damaged", "twice": "double", "expiry": "valid", "expire": "valid", "money": "charge",
            "charged": "charge"}
# Words that say nothing about the topic here: the store name, the person and "how long does it take".
GENERIC = {"shopnova", "customer", "take", "long"}
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"])")


def _stem(tok: str) -> str:
    # deliberately crude plural folding: refunds -> refund, days -> day (keeps "business", "address")
    if len(tok) > 3 and tok.endswith("s") and not tok.endswith("ss"):
        return tok[:-1]
    return tok


def tokenize(text: str) -> list[str]:
    return [_stem(t) for t in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)?", text.lower()) if t not in STOP]


def tokenize_with_synonyms(text: str) -> list[str]:
    return [SYNONYMS.get(t, t) for t in tokenize(text) if t not in GENERIC]


def load_policies(kb_path: str | Path) -> list[dict]:
    rows = [json.loads(x) for x in Path(kb_path).read_text(encoding="utf-8").splitlines() if x.strip()]
    return [a for a in rows if a.get("approved", False)]


def load_chunks(kb_path: str | Path) -> list[dict]:
    chunks = []
    for line in Path(kb_path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        a = json.loads(line)
        if not a.get("approved", False):
            continue                                   # only approved knowledge may be cited
        for p_no, para in enumerate([p for p in a["body"].split("\n\n") if p.strip()], start=1):
            chunks.append({
                "chunk_id": f"{a['kb_id']}_p{p_no}",
                "article_id": a["kb_id"], "title": a["title"], "version": a["version"],
                "paragraph": p_no, "text": para.strip(),
                "sentences": [s.strip() for s in SENT_SPLIT.split(para.strip()) if s.strip()],
            })
    if not chunks:
        raise ValueError("Knowledge base contains no approved paragraphs")
    return chunks


class KBRAGService:
    """Deterministic retrieval-grounded backend over approved KB paragraphs."""

    def __init__(self, chunks: list[dict], *, abstain_threshold: float = 0.20,
                 max_chunks: int = 2, max_sentences_per_chunk: int = 2):
        self.chunks = chunks
        self.abstain_threshold = abstain_threshold
        self.max_chunks = max_chunks
        self.max_sentences_per_chunk = max_sentences_per_chunk
        self.calls = 0
        # The title is part of each document so that a short question like "gift card validity" finds its article.
        docs = [f"{c['title']}. {c['text']}" for c in chunks]
        self.vectorizer = TfidfVectorizer(tokenizer=tokenize_with_synonyms, token_pattern=None, lowercase=False,
                                          ngram_range=(1, 2), sublinear_tf=True)
        self.matrix = self.vectorizer.fit_transform(docs)          # rows are L2-normalised
        # Each sentence is indexed too: a short question is diluted by a long paragraph (final exam).
        self.sentence_owner = np.array([i for i, c in enumerate(chunks) for _ in c["sentences"]])
        self.sentence_matrix = self.vectorizer.transform(
            [f"{c['title']}. {s}" for c in chunks for s in c["sentences"]])
        self.articles = {c["article_id"]: c["title"] for c in chunks}

    # -- retrieval only (used by eval and by the trace) --
    def score(self, question: str, article_id: str | None = None) -> list[tuple[float, dict]]:
        q = self.vectorizer.transform([question])
        sims = (self.matrix @ q.T).toarray().ravel()            # paragraph similarity ...
        best = np.zeros_like(sims)
        np.maximum.at(best, self.sentence_owner, (self.sentence_matrix @ q.T).toarray().ravel())
        sims = (sims + best) / 2                                 # ... averaged with its best sentence
        order = np.argsort(-sims, kind="stable")
        ranked = [(float(sims[i]), self.chunks[i]) for i in order]
        if article_id is not None:
            ranked = [(s, c) for s, c in ranked if c["article_id"] == article_id]
        return ranked

    def _best_sentences(self, question: str, chunk: dict) -> list[str]:
        q_terms = set(tokenize_with_synonyms(question))
        scored = []
        for idx, s in enumerate(chunk["sentences"]):
            overlap = len(q_terms & set(tokenize_with_synonyms(s)))
            scored.append((overlap, -idx, s))
        scored.sort(reverse=True)
        best = [s for ov, _, s in scored[: self.max_sentences_per_chunk] if ov > 0] or [chunk["sentences"][0]]
        # keep the article's original order so the answer reads naturally
        return [s for s in chunk["sentences"] if s in best]

    def draft_for(self, article_id: str, question: str, condition_texts: list[str]) -> tuple[list[str], RAGSource]:
        """Cited sentences for a case whose conditions were checked: the paragraph that states those conditions."""
        query = f"{question} {' '.join(condition_texts)}"
        score, chunk = self.score(query, article_id)[0]
        src = RAGSource("S1", article_id, chunk["title"], chunk["paragraph"], chunk["version"], round(score, 3))
        return [f"{s} [S1]" for s in self._best_sentences(query, chunk)], src

    def ask(self, request: RAGRequest) -> RAGResult:
        self.calls += 1
        q = request.question.strip().lower()
        # Deterministic triggers that simulate backend failure paths (same idea as the Ch11 lab).
        if q == "simulate failure":
            raise RuntimeError("SIMULATED_INTERNAL_PATH")
        if q == "simulate unsuccessful":
            return RAGResult(False, error="simulated failure")
        if q == "simulate incomplete":
            return RAGResult(True)

        ranked = self.score(request.question, request.article_id)
        if not ranked or ranked[0][0] < self.abstain_threshold:
            top = ranked[0][0] if ranked else 0.0
            return RAGResult(True, RAGAnswer(False), [], error=f"top_score={top:.3f}")
        top = ranked[0][0]
        picked = [(s, c) for s, c in ranked[: self.max_chunks] if s >= max(self.abstain_threshold, 0.75 * top)]
        sentences, sources = [], []
        for i, (s, c) in enumerate(picked, start=1):
            cit = f"S{i}"
            sentences += [f"{sent} [{cit}]" for sent in self._best_sentences(request.question, c)]
            sources.append(RAGSource(cit, c["article_id"], c["title"], c["paragraph"], c["version"], round(s, 3)))
        return RAGResult(True, RAGAnswer(True, sentences), sources)
