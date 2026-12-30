"""Policy text on the page, usage log and alerts."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from copilot import monitoring as m
from test_language import _page

NOW = datetime(2027, 1, 5, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def log(tmp_path, monkeypatch):
    monkeypatch.setenv("SHOPNOVA_EVENTS_PATH", str(tmp_path / "events.jsonl"))
    return tmp_path / "events.jsonl"


def _requests(status, n, ms=5, age=1):
    return [{"event": "request", "status": status, "latency_ms": ms, "time": NOW - timedelta(days=age)} for _ in range(n)]


def test_no_alert_on_normal_use():
    assert m.summarize(_requests("answer", 30) + _requests("abstain", 10), NOW)["alerts"] == []


@pytest.mark.parametrize("events,part", [
    (_requests("answer", 10) + _requests("abstain", 10), "No matching policy"),
    (_requests("answer", 18) + _requests("error", 2), "Errors"),
    (_requests("answer", 20, ms=2000), "p95")])
def test_each_limit_raises_its_alert(events, part):
    alerts = m.summarize(events, NOW)["alerts"]
    assert len(alerts) == 1 and part in alerts[0]


def test_small_or_old_samples_raise_no_share_alert():
    assert m.summarize(_requests("abstain", 19), NOW)["alerts"] == []
    assert m.summarize(_requests("abstain", 50, age=8), NOW)["requests"] == 0


def test_one_wrong_draft_is_an_alert_until_resolved():
    m.record("wrong_draft", "req_1")
    assert "STOP" in m.summarize(m.load_events())["alerts"][0]
    m.record("resolved")
    assert m.summarize(m.load_events())["alerts"] == []


def test_a_damaged_line_does_not_hide_a_report(log):
    m.record("wrong_draft", "req_1")
    log.write_text("{broken\n" + log.read_text(encoding="utf-8"), encoding="utf-8")
    assert m.open_reports(m.load_events()) == ["req_1"]


def test_log_problem_does_not_stop_the_app(tmp_path, monkeypatch):
    monkeypatch.setenv("SHOPNOVA_EVENTS_PATH", str(tmp_path))        # a folder cannot be written as a file
    m.record("request", "req_1")
    assert m.load_events() == []


def test_page_opens_the_full_policy_and_logs_no_question_text(log):
    at = _page()
    at.button(key="ex_30").click().run()
    assert not at.exception and "Open policy KB-001" in [e.label for e in at.expander]
    assert any("selects \"Return item\" and prints the prepaid label" in x.value for x in at.markdown)      # a paragraph the draft leaves out
    assert any("Paragraph 1 (cited in this result)" == c.value for c in at.caption)
    row = json.loads(log.read_text(encoding="utf-8").splitlines()[0])
    assert row["status"] == "answer" and "sweater" not in log.read_text(encoding="utf-8")


def test_reporting_a_draft_warns_the_next_visitor():
    at = _page()
    at.button(key="ex_30").click().run()
    at.button(key="report_wrong").click().run()
    assert not at.exception and "Do not send drafts" in at.error[0].value
    assert "Tạm thời không gửi" in _page("vi").error[0].value


def test_review_result_has_no_report_button():
    at = _page()
    at.button(key="ex_31").click().run()
    assert "report_wrong" not in [b.key for b in at.button]
