"""The menu pages and the chatbot, with its ready-made questions."""
import re

import pytest

from copilot.chat import load_golden, next_request, reply_details
from copilot.language import question_for_search
from test_language import _page

RETURN = "Customer wants to return a sweater"
DAY_TYPE = {"days_since_delivery", "item_condition", "item_type"}


def _open(at, name):
    """AppTest cannot click the menu, so the page is opened by its registered address."""
    at._page_hash = next(h for h, page in at._registered_pages.items() if page["url_pathname"] == name)
    at.run()
    assert not at.exception
    return at


def _say(at, text):
    at.chat_input(key="chat_text").set_value(text).run()
    assert not at.exception
    return at


# ------------------------------------------------------------------ joining a reply with the question before it
@pytest.mark.parametrize("text,expected", [
    ("10 days, unused, regular item", {"days_since_delivery": 10, "item_condition": "unused", "item_type": "regular"}),
    ("received 2 weeks ago", {"days_since_delivery": 14}), ("yesterday", {"days_since_delivery": 1}),
    ("over 30 days", {}), ("thanks", {})])
def test_details_in_a_short_reply(text, expected):
    assert reply_details(text, DAY_TYPE) == expected


def test_only_missing_details_count():
    assert reply_details("10 days, unused", {"item_condition"}) == {"item_condition": "unused"}


def test_a_new_request_does_not_answer_the_old_question(service):
    pending = {"question": RETURN, "facts": {}, "missing": list(DAY_TYPE)}
    text = "Customer wants to exchange an unused shirt"
    assert next_request(text, pending, service.policies) == (text, {})


# ------------------------------------------------------------------ ready-made questions
def test_ready_questions_are_complete():
    g = load_golden()
    ids = [c["id"] for c in g["cases"]]
    assert len(ids) == len(set(ids)) and {i.split("-")[0] for i in ids} == set(g["topics"])
    policies = {step.get("policy") for c in g["cases"] for step in [c, *c.get("then", [])]} - {None}
    assert len(policies) == 20                          # every policy has at least one question
    for c in g["cases"]:
        for step in [c, *c.get("then", [])]:
            assert step["q"] and step["q_en"] and step["expect"] in {"answer", "clarify", "decision", "none", "refuse"}
            [re.compile(p) for p in step.get("must", []) + step.get("not", [])]


@pytest.mark.parametrize("language", ["vi", "en"])
def test_ready_questions_give_the_expected_reply(service, language):
    import sys
    from test_language import ROOT
    sys.path.insert(0, str(ROOT / "eval"))
    from run_golden_chat import check
    wrong = {c["id"] for c in load_golden()["cases"] if check(c, service, language)}
    assert wrong == {c["id"] for c in load_golden()["cases"] if language in c.get("known_miss", [])}


# ------------------------------------------------------------------ pages
def test_result_opens_on_the_answer_page_without_the_form():
    at = _page()
    at.button(key="ex_30").click().run()
    assert at.success and not at.text_area


def test_pages_without_a_question():
    at = _open(_page(), "answer")
    assert "no answer yet" in at.info[0].value
    assert _open(at, "notes").text_input(key="mem_text") is not None


def test_ticket_and_language_survive_a_page_change():
    at = _page()
    at.selectbox(key="ticket_id").set_value("TCK-1043").run()
    at.radio(key="ui_lang").set_value("vi").run()
    at.button(key="ex_30").click().run()
    assert at.selectbox(key="ticket_id").value == "TCK-1043" and "Đã có bản nháp" in at.success[0].value


def test_chat_asks_for_details_and_then_drafts():
    at = _open(_page("vi"), "chatbot")
    _say(at, "Khách muốn trả một chiếc áo")
    assert "Cần thêm thông tin" in at.warning[0].value
    _say(at, "10 ngày, chưa dùng, hàng thường")
    assert "Đã có bản nháp" in at.success[0].value and len(at.chat_message) == 4


def test_chat_details_can_be_chosen():
    at = _open(_page(), "chatbot")
    _say(at, RETURN)
    at.number_input(key="chat_days_since_delivery").set_value(31)
    at.selectbox(key="chat_item_condition").set_value("unused")
    at.selectbox(key="chat_item_type").set_value("regular")
    next(b for b in at.button if b.label == "Send details").click().run()
    assert not at.exception and "Needs a person's decision" in at.error[0].value


def test_chat_ready_question():
    at = _open(_page("vi"), "chatbot")
    # otherwise Streamlit pulls the page to its end whenever the list of questions opens
    assert not at.chat_input(key="chat_text").proto.is_auto_positioned_at_bottom
    at.selectbox(key="chat_topic").set_value("bh").run()
    at.button(key="ready_bh-01").click().run()
    assert not at.exception and at.success and any("12 tháng" in m.value for m in at.markdown)


def test_chat_never_keeps_a_card_number():
    at = _open(_page(), "chatbot")
    _say(at, "Card 4111 1111 1111 1111, refund?")
    assert at.warning and not at.chat_message and "4111" not in str([m.value for m in at.markdown])


def test_open_question_stays_with_its_ticket():
    at = _open(_page(), "chatbot")
    _say(at, RETURN)
    at.selectbox(key="ticket_id").set_value("TCK-1043").run()
    _say(at, "10 days, unused, regular item")
    assert not at.success                               # the other ticket has no open question


def test_question_for_search_keeps_details():
    assert question_for_search("10 ngày, chưa dùng, hàng thường") == "10 days , unused , regular item"
