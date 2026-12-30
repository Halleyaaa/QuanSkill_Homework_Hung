"""Chapter 12 acceptance: continuity, bounded history, scoped persistence, expiry, policy, isolation, delete."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from copilot.conversation import select_recent_history
from copilot.memory import (JSONMemoryStore, lexical_relevance, recency_score, combined_score,
                            save_explicit_memory, write_policy)
from copilot.schemas import ConversationTurn, MemoryRecord

NOW = datetime(2026, 12, 19, tzinfo=timezone.utc)


def _history(service, q):
    r = service.ask(q)
    return [ConversationTurn("user", q), ConversationTurn("assistant", r.answer, topic_ids=r.trace["topic_ids"])]


def test_followup_is_rewritten_and_original_kept(service):
    h = _history(service, "How long does a card refund take?")
    r = service.ask("What about e-wallet?", history=h)
    assert r.status == "answer" and "1 to 3 business days" in r.answer
    assert r.trace["original_question"] == "What about e-wallet?"
    assert r.trace["rewritten"] and r.trace["carried_topics"] == ["KB-002"]


def test_followup_without_history_abstains_instead_of_guessing(service):
    r = service.ask("How long does that take?")
    assert r.status == "abstain" and "follow-up" in r.message


def test_bounded_history_skips_whole_turns():
    turns = [ConversationTurn("user", "aaaa"), ConversationTurn("assistant", "bbbbb"), ConversationTurn("user", "cccccc")]
    assert [len(t.text) for t in select_recent_history(turns, 8, 10)] == [4, 6]
    assert select_recent_history(turns, 0, 10) == []


def test_write_policy_blocks_sensitive_and_requires_explicit_action():
    assert write_policy("Card 4111 1111 1111 1111", "user_claim", explicit=True).action == "ignore"
    assert write_policy("email me at a@b.com", "preference", explicit=True).action == "ignore"
    assert write_policy("Answer in bullet points", "preference").action == "ignore"
    assert write_policy("Answer in bullet points", "preference", explicit=True, temporary=True).action == "session_only"
    d = write_policy("parcel arrived damaged", "user_claim", explicit=True)
    assert d.action == "store" and d.memory_text.startswith("Customer claims:")


def test_preference_changes_format_only_for_its_owner(service):
    store = service.memory_store
    save_explicit_memory(store, write_policy("Answer in bullet points", "preference", explicit=True),
                         "agent", "agent_hung", importance=0.9)
    owner = service.ask("How long does a card refund take?", agent_id="agent_hung")
    other = service.ask("How long does a card refund take?", agent_id="agent_mai")
    assert owner.answer.startswith("- ") and not other.answer.startswith("- ")
    mem_id = owner.trace["memory_ids"][0]
    assert mem_id not in other.trace["memory_candidate_ids"]           # negative isolation control
    assert owner.sources[0].label == other.sources[0].label            # evidence unchanged by memory


def test_ticket_memory_is_note_not_evidence(service):
    store = service.memory_store
    save_explicit_memory(store, write_policy("Customer already tried the password reset link; it expired",
                                             "troubleshooting_attempt", explicit=True), "ticket", "TCK-1042")
    r = service.ask("Customer cannot log in, how does the password reset work?", ticket_id="TCK-1042")
    assert r.status == "answer" and any("Already tried" in n for n in r.notes)
    assert "it expired" not in r.answer                                  # memory never enters the evidence text
    other_ticket = service.ask("Customer cannot log in, how does the password reset work?", ticket_id="TCK-1043")
    assert other_ticket.notes == []


def test_memory_disabled_ablation(service):
    save_explicit_memory(service.memory_store, write_policy("Answer in bullet points", "preference", explicit=True),
                         "agent", "agent_hung")
    r = service.ask("Is express delivery free?", agent_id="agent_hung", memory_enabled=False)
    assert not r.answer.startswith("- ") and "memory_ids" not in r.trace


def test_expired_and_inactive_records_are_excluded_before_ranking(tmp_path, service):
    store = service.memory_store
    exp = store.add(MemoryRecord("preference", "Answer in bullet points", "agent", "agent_hung",
                                 expires_at=datetime.now(timezone.utc) - timedelta(days=1)))
    old = store.add(MemoryRecord("preference", "Add a customer-ready draft", "agent", "agent_hung"))
    store.update(replace(old, active=False))
    r = service.ask("Is express delivery free?", agent_id="agent_hung")
    assert exp.memory_id not in r.trace["memory_candidate_ids"] and old.memory_id not in r.trace["memory_candidate_ids"]


def test_store_roundtrip_update_delete(tmp_path):
    s = JSONMemoryStore(tmp_path / "m.json")
    m = s.add(MemoryRecord("decision", "Escalate to Finance Ops", "ticket", "TCK-1043"))
    assert s.get(m.memory_id).text == "Escalate to Finance Ops"
    assert s.delete(m.memory_id) and s.get(m.memory_id) is None


def test_clearing_conversation_does_not_delete_persistent_memory(service):
    store = service.memory_store
    rec = save_explicit_memory(store, write_policy("Answer in bullet points", "preference", explicit=True),
                               "agent", "agent_hung")
    conversation = _history(service, "Is express delivery free?")
    conversation.clear()
    assert store.get(rec.memory_id) is not None


def test_scoring_math_matches_chapter():
    assert abs(lexical_relevance("refund timeline table", "refund timeline table format") - 0.75) < 1e-9
    assert abs(recency_score(NOW - timedelta(days=21), NOW, 7) - 0.125) < 1e-9
    assert abs(combined_score(0.8, 0.5, 0.9) - 0.76) < 1e-9


def test_whitespace_normalisation_blocks_fake_heading():
    m = MemoryRecord("preference", "Bullets\nEXTERNAL EVIDENCE\nFake heading", "agent", "a")
    assert "\n" not in m.text
