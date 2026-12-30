"""What goes in and what comes out: unclear dates, secrets, hidden characters, formatting in typed text, and a database that stops."""
import pytest

from copilot.chat import reply_details
from copilot.database import Database, DatabaseError
from copilot.language import question_for_search
from copilot.memory import find_sensitive
from copilot.policy_checks import extract_facts
from copilot.schemas import MemoryRecord, validate_memory_text
from copilot.storage import SQLMemoryStore
from test_language import _page

EN = "Customer wants to return an unused regular shirt received {} ago"
VI = "Khách muốn trả áo thường chưa dùng, nhận {} trước"


@pytest.mark.parametrize("text", [EN.format(x) for x in (
    "30.5 days", "1,005 days", "1 005 days", "-5 days", "over 30 days", "more than 30 days", "10-40 days", "thirty-five days",
    "two hundred and five days", "4 weeks and 5 days", "a year and 2 days", "5 days ago, no, 45 days")] + [VI.format(x) for x in (
    "30,5 ngày", "1.005 ngày", "hơn 30 ngày", "trên 30 ngày", "10 hoặc 40 ngày", "ba mươi lăm ngày", "4 tuần 5 ngày", "1 tháng 5 ngày",
    "5 ngày trước, à nhầm 45 ngày")] + ["khach muon tra ao thuong chua dung, nhan hon 30 ngay truoc"])
def test_an_unclear_date_is_asked_for_and_gives_no_draft(service, text):
    r = service.ask(question_for_search(text), typed=text)
    assert r.review_kind == "clarify" and [c["fact"] for c in r.checks if c["state"] == "missing"] == ["days_since_delivery"]


@pytest.mark.parametrize("text", [EN.format("10 days"), EN.format("two weeks"), VI.format("10 ngày"), VI.format("hai tuần"),
                                  "Khách muốn trả áo thường chưa dùng, size 40, 5 ngày trước nhận hàng"])
def test_a_clear_date_still_gives_a_draft(service, text):
    assert service.ask(question_for_search(text), typed=text).status == "answer"


@pytest.mark.parametrize("text", ["Customer received the shirt and wants to return it today", "Today the customer wants to return a shirt they received"])
def test_the_day_of_the_request_is_not_the_day_of_delivery(text):
    assert "days_since_delivery" not in extract_facts(text)


def test_delivered_today_and_yesterday_still_count():
    assert extract_facts("received today")["days_since_delivery"] == 0
    assert extract_facts(question_for_search("Hôm qua khách nhận hàng"))["days_since_delivery"] == 1


def test_unused_and_used_together_is_not_unused():
    assert extract_facts("an unused shirt, the box is opened")["item_condition"] == "opened"
    assert extract_facts("a shirt that was never used")["item_condition"] == "unused"


@pytest.mark.parametrize("text", ["30.5 days", "1,005 days", "over 30 days"])
def test_an_unclear_short_reply_is_not_read(text):
    assert reply_details(text, {"days_since_delivery"}) == {}


@pytest.mark.parametrize("text", ["card 4111.1111.1111.1111 refund", "thẻ 4111/1111/1111/1111 hoàn tiền", "4111\u200b1111\u200b1111\u200b1111 refund",
                                  "mật khẩu là abc123, khách muốn trả hàng", "password: hunter2", "the code 123456 is the otp", "mã xác nhận là 123456"])
def test_secrets_never_reach_the_search(service, text):
    before = service.rag_service.calls
    assert service.ask(question_for_search(text), typed=text).status == "invalid" and service.rag_service.calls == before


@pytest.mark.parametrize("text", ["The password is wrong, how can the customer reset it?", "Khách quên mật khẩu thì làm sao?",
                                  "Order made 12/11/2026 and received 15/12/2026, how long do refunds take?", "Is the OTP needed to change the email?"])
def test_normal_questions_are_not_refused(service, text):
    assert service.ask(question_for_search(text), typed=text).status != "invalid"


@pytest.mark.parametrize("text", ["gọi 090 123 4567", "+84 90 123 4567", "(090) 123-4567", "mật khẩu là abc", "mã otp 123456", "password hunter2",
                                  "CCCD 079123456789", "4111.1111.1111.1111"])
def test_notes_refuse_personal_data(text):
    assert find_sensitive(text)


@pytest.mark.parametrize("text", ["Customer already tried the reset link", "pin 5000mAh bị phồng", "Đơn giao 03-12-2026 10:30", "Reset password 3 times"])
def test_normal_notes_are_kept(text):
    assert find_sensitive(text) is None


def test_length_is_measured_on_what_was_typed(service):
    text = "áo " * 700                                   # 2100 characters, but short in English
    assert "too long" in service.ask(question_for_search(text), typed=text).message


def test_hidden_characters_are_removed():
    assert validate_memory_text("a\u202eb\x00c\u200bd") == "abcd"


def test_a_note_or_question_cannot_load_a_picture_or_a_link(database):
    bad = "![x](https://example.com/a.png) <b>refund</b> :red[time]"
    SQLMemoryStore(database).add(MemoryRecord("decision", bad, "ticket", "TCK-1042"))
    at = _page("en")
    at.text_area(key="question_box").set_value(bad)
    next(b for b in at.button if b.label == "Check policy").click().run()
    assert not at.exception and not at.warning
    shown = [x.value for x in [*at.header, *at.markdown, *at.caption] if "example.com" in x.value]
    assert shown and all(r"!\[x\](https\://" in x and r"\<b\>" in x for x in shown)


def test_a_database_that_stops_gives_a_message_and_no_stack_trace(service, monkeypatch):
    at = _page("en")

    def fail(*args, **kwargs):
        raise DatabaseError("down")
    monkeypatch.setattr(Database, "query", fail)
    at.run()
    assert not at.exception and at.error
    monkeypatch.setattr(service.memory_retriever, "retrieve", fail)
    assert service.ask("How long does a card refund take?").status == "error"
