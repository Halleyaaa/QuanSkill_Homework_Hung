"""Final exam (project C1) acceptance: policies, conditions, exceptions, review, baseline, frozen cases, UI."""
import hashlib
import json
import socket
from pathlib import Path

import pytest

from copilot.factory import build_baseline
from copilot.policy_checks import extract_facts

ROOT = Path(__file__).resolve().parents[1]
OK_RETURN = {"days_since_delivery": 10, "item_condition": "unused", "item_type": "regular"}
RETURN = "Customer wants to return an item"


def test_twenty_policies_and_week2_text_unchanged(service):
    assert len(service.policies) == 20
    old = [json.loads(x) for x in (ROOT / "data/knowledge_articles_w2.jsonl").read_text(encoding="utf-8").splitlines() if x]
    assert len(old) == 9 and all(service.policies[a["kb_id"]]["body"] == a["body"] for a in old)
    assert all(p["rule"] and p["exceptions"] and p["version"] for p in service.policies.values())


@pytest.mark.parametrize("days,status", [(0, "answer"), (29, "answer"), (30, "answer"), (31, "review")])
def test_return_window_boundary(service, days, status):
    r = service.ask(RETURN, facts={**OK_RETURN, "days_since_delivery": days})
    assert r.status == status and r.sources[0].label.startswith("KB-001")


@pytest.mark.parametrize("change", [{"item_condition": "opened"}, {"item_type": "final_sale"}, {"item_type": "gift_card"},
                                    {"item_type": "personalised"}])
def test_every_return_exception_needs_a_person(service, change):
    r = service.ask(RETURN, facts={**OK_RETURN, **change})
    assert (r.status, r.review_kind) == ("review", "decision") and r.answer is None


@pytest.mark.parametrize("missing", list(OK_RETURN))
def test_missing_fact_is_asked_for_and_never_guessed(service, missing):
    r = service.ask(RETURN, facts={k: v for k, v in OK_RETURN.items() if k != missing})
    assert (r.status, r.review_kind) == ("review", "clarify")
    assert [c["fact"] for c in r.checks if c["state"] == "missing"] == [missing]


def test_purchase_date_does_not_replace_delivery_date(service):
    r = service.ask("Customer bought an unused regular item 10 days ago and wants to return it")
    assert r.review_kind == "clarify" and extract_facts("bought 10 days ago") == {"days_since_purchase": 10}


def test_form_and_question_conflict_needs_a_person(service):
    r = service.ask("Customer wants to return an item delivered 5 days ago", facts={**OK_RETURN, "days_since_delivery": 40})
    assert r.review_kind == "decision" and r.checks[0]["state"] == "conflict"


@pytest.mark.parametrize("bad", [{"days_since_delivery": -1}, {"days_since_delivery": True}, {"item_type": "x"}, {"price": 1}])
def test_invalid_facts_never_reach_the_backend(service, bad):
    before = service.rag_service.calls
    assert service.ask(RETURN, facts=bad).status == "invalid" and service.rag_service.calls == before


def test_eligible_draft_is_copied_from_the_policy_and_shows_exceptions(service):
    r = service.ask(RETURN, facts=OK_RETURN)
    assert r.status == "answer" and "within 30 days" in r.answer and r.exceptions
    for s in r.answer.split(" [S1]"):
        assert s.strip() in service.policies["KB-001"]["body"]


def test_information_question_is_not_treated_as_a_case(service):
    r = service.ask("How long is the warranty for electronics?")
    assert r.status == "answer" and r.checks == []


def test_baseline_returns_nearest_policy_or_review():
    b = build_baseline()
    assert b.ask("When do loyalty points expire?").sources[0].label.startswith("KB-019")
    assert b.ask("zzz qqq").status == "review"


def test_evaluation_cases_are_still_frozen():
    frozen = json.loads((ROOT / "eval/cases_frozen.json").read_text(encoding="utf-8"))
    for split in ("dev", "test"):
        assert hashlib.sha256((ROOT / "eval" / frozen[split]["file"]).read_bytes()).hexdigest() == frozen[split]["sha256"]


def test_answering_opens_no_network_connection(service, monkeypatch):
    monkeypatch.setattr(socket.socket, "connect", lambda *a, **k: pytest.fail("network call"))
    assert service.ask(RETURN, facts=OK_RETURN).status == "answer"


def _page():
    from test_language import _page as page
    return page()


def _click(at, label):
    at.button[[b.label for b in at.button].index(label)].click().run()
    assert not at.exception


def test_page_clarify_then_answer():
    at = _page()
    at.text_area(key="question_box").set_value(RETURN)
    _click(at, "Check policy")
    assert "Need more information" in at.warning[0].value
    _click(at, "Add the missing details")                                       # back to the Question page
    assert at.text_area(key="question_box").value == RETURN                     # question kept while a detail is missing
    at.number_input(key="f_delivery").set_value(10)
    at.selectbox(key="f_condition").set_value("unused")
    at.selectbox(key="f_type").set_value("regular")
    _click(at, "Check policy")
    assert "Draft ready" in at.success[0].value and any("within 30 days of delivery. " in m.value for m in at.markdown)
    _click(at, "Ask another question")
    assert at.text_area(key="question_box").value == "" and at.number_input(key="f_delivery").value is None


@pytest.mark.parametrize("label,box,text", [("Return on day 30", "success", "Draft ready"),
                                            ("Return on day 31", "error", "Needs a person's decision"),
                                            ("Details missing", "warning", "Need more information"),
                                            ("No policy for it", "info", "No matching policy")])
def test_page_examples_show_each_result(label, box, text):
    at = _page()
    _click(at, label)
    assert text in getattr(at, box)[0].value
