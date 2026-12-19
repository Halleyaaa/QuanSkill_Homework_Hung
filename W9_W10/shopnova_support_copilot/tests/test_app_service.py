"""Chapter 11 acceptance: four outcomes, zero backend calls for invalid input, safe errors, scope, startup."""
import re

import pytest

from copilot.factory import build_service
from copilot.schemas import RAGResult
from copilot.service import SupportAppService


def test_answer_has_citation_and_readable_source(service):
    r = service.ask("How long does a card refund take?")
    assert r.status == "answer"
    assert "5 to 10 business days" in r.answer and "[S1]" in r.answer
    assert r.sources[0].label.startswith("KB-002 · Refund timeline · ¶1")
    assert r.request_id.startswith("req_") and r.latency_seconds is not None


def test_every_answer_sentence_is_copied_from_the_approved_kb(service):
    kb_text = " ".join(c["text"] for c in service.rag_service.chunks)
    for q in ["Can a customer return a final-sale item?", "Is express delivery free?",
              "How long is the warranty for electronics?"]:
        r = service.ask(q)
        assert r.status == "answer"
        for sentence in re.split(r"\s*\[S\d+\]\s*", r.answer):
            sentence = sentence.strip(" -")
            if sentence:
                assert sentence in kb_text, sentence


def test_out_of_scope_abstains(service):
    for q in ["What is the weather in Hanoi today?", "Recommend a good laptop", "What is the CEO salary?"]:
        assert service.ask(q).status == "abstain"


def test_invalid_inputs_never_reach_the_backend(service):
    before = service.rag_service.calls
    assert service.ask("   ").status == "invalid"
    assert service.ask("a" * 2001).status == "invalid"
    assert service.ask("refund", article_id="KB-999").status == "invalid"
    r = service.ask("Customer card is 4111 1111 1111 1111, refund?")
    assert r.status == "invalid" and "never collect" in r.message
    assert service.rag_service.calls == before


@pytest.mark.parametrize("trigger", ["simulate failure", "simulate unsuccessful", "simulate incomplete"])
def test_backend_failures_map_to_safe_error(service, trigger):
    r = service.ask(trigger)
    assert r.status == "error"
    assert "SIMULATED_INTERNAL_PATH" not in (r.message or "")


def test_missing_response_is_error_not_answer():
    class Broken:
        calls = 0
        def ask(self, request):
            return RAGResult(True, None)
    assert SupportAppService(Broken()).ask("refund?").status == "error"


def test_article_scope_is_enforced(service):
    assert service.ask("How long does a card refund take?", article_id="KB-003").status == "abstain"
    r = service.ask("How long does a card refund take?", article_id="KB-002")
    assert r.status == "answer" and all(s.label.startswith("KB-002") for s in r.sources)


def test_startup_guard_missing_kb(tmp_path):
    cfg = tmp_path / "cfg.json"
    cfg.write_text('{"kb_path": "data/missing.jsonl", "memory_path": "x.json", "abstain_threshold": 0.2,'
                   ' "max_chunks": 2, "max_sentences_per_chunk": 2}')
    with pytest.raises(FileNotFoundError):
        build_service(cfg)
