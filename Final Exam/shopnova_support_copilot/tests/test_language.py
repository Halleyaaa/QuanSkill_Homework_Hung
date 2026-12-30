"""English and Vietnamese: understanding, full translation of what is shown, language menu and notifications."""
import json
import re
import sys
from pathlib import Path

import pytest

from copilot.language import LANGUAGES, UI, Display, question_for_search
from copilot.vietnamese import is_vietnamese, to_english

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data"))
MARK = re.compile(r"[ăâđêôơưàảãáạèẻẽéẹìỉĩíịòỏõóọùủũúụ]", re.I)


def test_translation_file_matches_the_current_policies():
    from build_policies_vi import build
    assert json.loads((ROOT / "data/policies_vi.json").read_text(encoding="utf-8")) == build()


def test_translations_keep_every_number():
    """A wrong number in a translated policy is the most harmful translation error."""
    texts = json.loads((ROOT / "data/policies_vi.json").read_text(encoding="utf-8"))["texts"]
    words = {"one": "1", "once": "1", "two": "2", "third": "3"}
    vi_words = {"một": "1", "hai": "2", "ba": "3"}
    for en, vi in texts.items():
        digits = sorted(re.findall(r"\d+", re.sub(r"(?<=\d)[,.](?=\d{3})", "", en)))
        vi_digits = sorted(re.findall(r"\d+", re.sub(r"(?<=\d)[,.](?=\d{3})", "", vi)))
        assert digits == vi_digits, (en, vi)
        for w, n in words.items():
            if w in {"two", "third"} and re.search(rf"\b{w}\b", en, re.I):
                assert any(re.search(rf"\b{v}\b", vi, re.I) for v, m in vi_words.items() if m == n), (en, vi)


def test_every_label_exists_in_both_languages():
    assert all(len(v) == 2 and all(v) for v in UI.values())


@pytest.mark.parametrize("text", ["Customer wants to return a sweater", "How long does a card refund take?", "gift card expiry"])
def test_english_is_passed_on_unchanged(text):
    assert not is_vietnamese(text) and question_for_search(text) == text


def test_instalments_are_not_read_as_a_return():
    assert "return" not in to_english("Khách muốn trả góp") and "return" in to_english("Khách muốn trả hàng")


@pytest.mark.parametrize("text,part", [("nhận 10 ngày trước", "received 10 days ago"), ("cách đây hai tuần", "2 weeks ago"),
                                       ("đã nhận được 3 ngày rồi", "3 days ago"), ("nhan 10 ngay truoc, khach muon tra", "10 days ago")])
def test_dates(text, part):
    assert part in to_english(text)


def test_a_time_limit_is_not_a_date():
    assert "ago" not in to_english("trong vòng 30 ngày")


@pytest.mark.parametrize("days,status", [(30, "answer"), (31, "review")])
def test_vietnamese_return_boundary(service, days, status):
    r = service.ask(question_for_search(f"Khách muốn trả áo thường chưa dùng, nhận {days} ngày trước"))
    assert r.status == status


def test_card_number_is_refused_in_vietnamese(service):
    before = service.rag_service.calls
    assert service.ask(question_for_search("Thẻ của khách là 4111 1111 1111 1111, hoàn tiền giúp")).status == "invalid"
    assert service.rag_service.calls == before


def _page(lang=None, user="agent_hung"):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
    if lang:
        at.query_params["lang"] = lang
    if user:
        at.session_state["user"] = {"username": user, "full_name": "Test Agent"}
    return at.run()


@pytest.mark.parametrize("key,box", [("ex_30", "success"), ("ex_31", "error"), ("ex_missing", "warning"), ("ex_none", "info")])
def test_vietnamese_page_shows_no_english_result_text(key, box):
    at = _page("vi")
    at.button(key=key).click().run()
    assert not at.exception and MARK.search(getattr(at, box)[0].value)
    shown = " ".join([getattr(at, box)[0].value] + [m.value for m in at.markdown])
    assert not re.search(r"\b(customer|within|must|cannot|please|the)\b", shown, re.I), shown
    assert at.toast[0].value == UI["toast_sent"][1]


def test_language_menu_switches_the_page_and_the_shown_result():
    at = _page()
    at.button(key="ex_30").click().run()
    at.radio(key="ui_lang").set_value("vi").run()
    assert not at.exception and "Đã có bản nháp" in at.success[0].value
    assert any("trong vòng 30 ngày" in m.value for m in at.markdown)


def test_notification_says_when_a_question_was_not_sent():
    at = _page()
    at.text_area(key="question_box").set_value("  ")
    at.button[[b.label for b in at.button].index("Check policy")].click().run()
    assert at.toast[0].value == UI["toast_not_sent"][0]


def test_languages():
    assert set(LANGUAGES) == {"en", "vi"}
    with pytest.raises(ValueError):
        Display("fr")
