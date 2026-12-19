"""ShopNova Support Copilot — thin Streamlit page (Chapter 11) with controlled memory (Chapter 12).

Run:  python -m streamlit run app.py
The page only renders and collects input; all product rules live in src/copilot/service.py.
"""
import logging
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from copilot.factory import artifact_version, build_service, load_config  # noqa: E402
from copilot.memory import save_explicit_memory, write_policy  # noqa: E402
from copilot.schemas import ConversationTurn  # noqa: E402

logging.basicConfig(level=logging.INFO)
st.set_page_config(page_title="ShopNova Support Copilot", page_icon="🛟", layout="wide")


@st.cache_resource(max_entries=1, show_spinner="Loading knowledge base and memory store...")
def get_service(version: str):
    return build_service()


try:
    CFG = load_config()
    service = get_service(artifact_version())
except Exception as exc:  # startup guard: a clear message instead of a stack trace
    logging.getLogger("shopnova.ui").warning("Startup failed: %s", type(exc).__name__)
    st.error("The Support Copilot is currently unavailable. Check the knowledge-base artifact and config.")
    st.stop()

store = service.memory_store
TYPE_LABEL = {"preference": "Preference", "troubleshooting_attempt": "Tried already",
              "user_claim": "Customer claim", "decision": "Decision"}

# ------------------------------------------------------------------ sidebar: trusted identity + memory
with st.sidebar:
    st.header("Session")
    agent_id = st.selectbox("Signed-in agent (simulated login)", list(CFG["agents"]),
                            format_func=lambda a: CFG["agents"][a], key="agent_id")
    ticket_id = st.selectbox("Active ticket", list(CFG["tickets"]),
                             format_func=lambda t: f"{t} · {CFG['tickets'][t]}", key="ticket_id")
    memory_enabled = st.toggle("Use memory", value=True, key="memory_enabled")
    st.divider()
    st.subheader("Memory inspector")
    st.caption("Only records in your scopes are shown. Memory is context, not evidence.")
    for scope_type, scope_id, title in [("agent", agent_id, "My preferences"), ("ticket", ticket_id, f"Ticket {ticket_id}")]:
        records = store.list_for_scope(scope_type, scope_id)
        st.markdown(f"**{title}** ({len(records)})")
        for m in records:
            c1, c2 = st.columns([4, 1])
            c1.caption(f"{TYPE_LABEL[m.memory_type]} · {m.text}")
            if c2.button("🗑", key=f"del_{m.memory_id}", help="Delete this memory"):
                store.delete(m.memory_id)
                st.rerun()
    st.divider()
    if st.button("Clear conversation (session only)", key="clear_conv"):
        st.session_state.setdefault("conversations", {}).pop((agent_id, ticket_id), None)
        st.session_state.pop("last_feedback", None)
        st.rerun()
    st.caption(f"Service version {artifact_version()}")

# ------------------------------------------------------------------ main page
st.title("🛟 ShopNova Support Copilot")
st.caption("Tier-1 agent assistant · answers ONLY from 9 approved ShopNova KB articles (synthetic) · "
           "extractive, no LLM · TF-IDF retrieval with abstention · memory saved locally in JSON")

conversations = st.session_state.setdefault("conversations", {})
turns: list[ConversationTurn] = conversations.setdefault((agent_id, ticket_id), [])
details = st.session_state.setdefault("details", {})        # turn_id -> response (sources, notes, trace)

for turn in turns:
    with st.chat_message(turn.role, avatar="🧑‍💼" if turn.role == "user" else "🛟"):
        st.markdown(turn.text)
        d = details.get(turn.turn_id)
        if d is not None:
            if d.trace.get("rewritten"):
                st.caption(f"🔁 Follow-up rewritten for retrieval: “{d.trace['retrieval_question']}” "
                           f"(original question kept: “{d.trace['original_question']}”)")
            for note in d.notes:
                st.info(f"🗂️ {note}")
            if d.sources:
                with st.expander(f"Inspect sources ({len(d.sources)})"):
                    for s in d.sources:
                        st.write(f"[{s.citation}] {s.label}")
                        st.caption(f"Retrieval score (TF-IDF cosine, not a probability): {s.score:.3f}")
            with st.expander("Trace"):
                st.json(d.trace, expanded=1)

with st.form("ask_form", clear_on_submit=True):
    question = st.text_area("Question from the ticket", height=80, key="question_box",
                            placeholder="e.g. How long does a card refund take?")
    catalog = service.article_catalog
    scope = st.selectbox("Search in", [None] + sorted(catalog),
                         format_func=lambda a: "All approved articles" if a is None else f"{a} · {catalog[a]}")
    submitted = st.form_submit_button("Ask copilot", type="primary")

if submitted:
    with st.spinner("Retrieving approved evidence..."):
        r = service.ask(question, article_id=scope, history=turns, agent_id=agent_id,
                        ticket_id=ticket_id, memory_enabled=memory_enabled)
    st.session_state.last_feedback = None
    if r.status in {"answer", "abstain"}:
        turns.append(ConversationTurn("user", question.strip()))
        reply = r.answer if r.status == "answer" else f"⚠️ {r.message}"
        bot = ConversationTurn("assistant", reply, source_ids=r.trace.get("rag_chunk_ids", []),
                               topic_ids=r.trace.get("topic_ids", []))
        turns.append(bot)
        details[bot.turn_id] = r
        st.rerun()
    else:
        st.session_state.last_feedback = r

fb = st.session_state.get("last_feedback")
if fb is not None:
    if fb.status == "invalid":
        st.warning(fb.message)
    else:
        st.error(fb.message)
        st.caption(f"Request ID: {fb.request_id}")

# ------------------------------------------------------------------ explicit memory write (Ch12 §12.56)
with st.expander("💾 Save to memory", expanded=True):
    with st.form("memory_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        mtype = c1.selectbox("Type", list(TYPE_LABEL), format_func=TYPE_LABEL.get, key="mem_type")
        where = c2.radio("Scope", ["agent", "ticket"], horizontal=True, key="mem_scope",
                         format_func=lambda s: "Me (all my tickets)" if s == "agent" else f"This ticket ({ticket_id})")
        text = st.text_input("What should be remembered?", key="mem_text",
                             placeholder="e.g. Answer in bullet points / Customer already tried the reset link")
        temporary = st.checkbox("Temporary: this conversation only", key="mem_temp")
        saved = st.form_submit_button("Save memory")
    if saved:
        try:
            decision = write_policy(text, mtype, explicit=True, temporary=temporary)
        except ValueError:
            st.session_state.mem_feedback = ("warning", "Memory text must be 1–300 characters.")
        else:
            scope_id = agent_id if where == "agent" else ticket_id
            rec = save_explicit_memory(store, decision, where, scope_id,
                                       importance=0.9 if mtype == "preference" else 0.7)
            if rec is not None:
                st.session_state.mem_feedback = ("success", f"Saved {TYPE_LABEL[mtype].lower()} for {where} "
                                                            f"{scope_id} ({rec.memory_id}).")
            elif decision.action == "session_only":
                st.session_state.mem_feedback = ("info", decision.reason)
            else:
                st.session_state.mem_feedback = ("warning", decision.reason)
        st.rerun()
    kind_msg = st.session_state.pop("mem_feedback", None)
    if kind_msg:
        getattr(st, kind_msg[0])(kind_msg[1])
