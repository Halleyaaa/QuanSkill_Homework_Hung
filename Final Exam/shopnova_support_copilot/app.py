"""ShopNova Support Copilot — thin Streamlit page (Chapter 11) with controlled memory (Chapter 12)
and case checks against policy conditions (final exam, project C1). English and Vietnamese.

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
from copilot.language import LANGUAGES, Display, question_for_search  # noqa: E402
from copilot.memory import save_explicit_memory, write_policy  # noqa: E402
from copilot.monitoring import load_events, open_reports, record, record_request  # noqa: E402
from copilot.policy_checks import FACT_OPTIONS  # noqa: E402
from copilot.schemas import ConversationTurn  # noqa: E402

logging.basicConfig(level=logging.INFO)
st.set_page_config(page_title="ShopNova Support Copilot", layout="centered")


@st.cache_resource(max_entries=1, show_spinner="Loading policies...")
def get_service(version: str):
    return build_service()


# The language is kept in the address (?lang=vi), so it survives a reload and can be shared as a link.
if "ui_lang" not in st.session_state:
    st.session_state.ui_lang = st.query_params.get("lang") if st.query_params.get("lang") in LANGUAGES else "en"
t = Display(st.session_state.ui_lang)
# Streamlit shows notifications at the top right; this app shows them at the bottom right.
st.html("<style>[data-testid='stToastContainer']{top:auto !important;bottom:1.5rem !important;right:1.5rem !important;}</style>")

try:
    CFG = load_config()
    service = get_service(artifact_version())
except Exception as exc:  # startup guard: a clear message instead of a stack trace
    logging.getLogger("shopnova.ui").warning("Startup failed: %s", type(exc).__name__)
    st.error(t("unavailable"))
    st.stop()

store = service.memory_store
NOTE_TYPES = {"preference": "preference", "troubleshooting_attempt": "troubleshooting_attempt",
              "user_claim": "user_claim", "decision": "decision_note"}
FORM_KEYS = {"days_since_delivery": "f_delivery", "days_since_purchase": "f_purchase", "item_condition": "f_condition",
             "item_type": "f_type", "order_status": "f_order"}
EMPTY_FORM = {"question_box": "", **{k: None for k in FORM_KEYS.values()}}
KNOWN = {"item_condition": "unused", "item_type": "regular"}
EXAMPLES = [("ex_30", "ex_sweater", {**KNOWN, "days_since_delivery": 30}), ("ex_31", "ex_sweater", {**KNOWN, "days_since_delivery": 31}),
            ("ex_missing", "ex_sweater", {}), ("ex_none", "ex_instalments", {})]


def remember_language():
    st.query_params["lang"] = st.session_state.ui_lang


def run_example(text: str, example_facts: dict):
    st.session_state.update({**EMPTY_FORM, "question_box": text,
                             **{FORM_KEYS[k]: v for k, v in example_facts.items()}, "auto_submit": True})


def show_policy(d):
    """The full text of each cited policy, so the agent can check the draft against its source."""
    cited = {}
    for s in d.sources:                                 # label: "KB-001 · Return policy · ¶1 · v3.1"
        pid, _, paragraph, _ = s.label.split(" · ")
        cited.setdefault(pid, set()).add(paragraph.lstrip("¶"))
    for pid, paragraphs in cited.items():
        policy = service.policies[pid]
        with st.expander(t("open_policy", p=pid)):
            st.markdown(f"**{t.title(policy['title'])}** · v{policy['version']}")
            for n, text in enumerate((p for p in policy["body"].split("\n\n") if p.strip()), start=1):
                mark = f" ({t('cited_here')})" if str(n) in paragraphs else ""
                st.caption(t("paragraph", n=n) + mark)
                st.markdown(t.policy_text(text))


def report_wrong(request_id: str):
    record("wrong_draft", request_id)
    st.session_state.toast = ("toast_reported", ":material/flag:")


def show_result(d):
    """One result: what to do, the draft if there is one, the conditions, the exceptions and the source."""
    if d.status == "answer":
        st.success(t("draft"))
        st.markdown(t.policy_text(d.answer))
    elif d.review_kind == "clarify":
        st.warning(f"{t('clarify')} {t.message(d)}")
    elif d.status == "review":
        st.error(f"{t('decision')} {t.message(d)}")
    else:
        st.info(f"{t('abstain')} {t.message(d)}")
    for note in d.notes:
        st.caption(note)
    if d.checks:
        conditions = [t.condition(c["text"]) for c in d.checks]
        st.table({t("col_condition"): [c[0].upper() + c[1:] for c in conditions],
                  t("col_case"): [f"{t.fact(c['fact'])}: {t.value(c['value'])}" for c in d.checks],
                  t("col_result"): [t(c["state"]) for c in d.checks]})
    if d.exceptions:
        st.markdown(f"**{t('exceptions')}**\n" + "".join(f"\n- {t.policy_text(e)}" for e in d.exceptions))
    for s in d.sources:
        st.caption(f"{t('source')} [{s.citation}]: {t.source(s.label)}")
    if d.trace.get("rewritten"):
        st.caption(f"{t('followup')}: {', '.join(d.trace['carried_topics'])}")


# ------------------------------------------------------------------ sidebar: trusted identity only
with st.sidebar:
    agent_id = st.selectbox(t("signed_in"), list(CFG["agents"]),
                            format_func=lambda a: CFG["agents"][a], key="agent_id")
    ticket_id = st.selectbox(t("ticket"), list(CFG["tickets"]),
                             format_func=lambda t: f"{t} · {CFG['tickets'][t]}", key="ticket_id")
    if st.button(t("clear"), key="clear_conv"):
        st.session_state.setdefault("conversations", {}).pop((agent_id, ticket_id), None)
        st.session_state.pop("last_feedback", None)
        st.rerun()
    st.caption(t("version", v=CFG["app_version"], n=len(service.policies)))

# ------------------------------------------------------------------ main page
left, right = st.columns([5, 1], vertical_alignment="center")
with right.popover(st.session_state.ui_lang.upper(), icon=":material/language:", help=t("display_language")):
    st.radio(t("display_language"), list(LANGUAGES), key="ui_lang", format_func=LANGUAGES.get, on_change=remember_language)
    st.radio(t("question_language"), ["auto", *LANGUAGES], key="question_lang", help=t("question_language_help"),
             format_func=lambda v: t("auto") if v == "auto" else LANGUAGES[v])
left.title("ShopNova Support Copilot")
st.markdown(t("intro"))
if "toast" in st.session_state:                         # set by the previous run, just before the page was redrawn
    message, icon = st.session_state.pop("toast")
    st.toast(t(message), icon=icon)

reported = open_reports(load_events())
if reported:
    st.error(t("stop", ids=", ".join(reported)))

conversations = st.session_state.setdefault("conversations", {})
turns: list[ConversationTurn] = conversations.setdefault((agent_id, ticket_id), [])
details = st.session_state.setdefault("details", {})        # turn_id -> response (sources, notes, trace)
latest = details.get(turns[-1].turn_id) if turns else None
missing = {c["fact"] for c in latest.checks if c["state"] == "missing"} if latest else set()

with st.expander(t("help_title"), expanded=not turns):
    st.markdown(t("help_steps"))
    st.markdown(f"**{t('try')}**")
    for col, (label, text, example_facts) in zip(st.columns(len(EXAMPLES)), EXAMPLES):
        col.button(t(label), key=label, on_click=run_example, args=(t(text), example_facts), width="stretch")

# Values for the next form (cleared after a result, kept while a detail is missing) must be set before the widgets exist.
for key, value in st.session_state.pop("next_form", {}).items():
    st.session_state[key] = value


def days(col, name, hint):
    return col.number_input(t.fact(name), 0, 3650, None, 1, key=FORM_KEYS[name], placeholder=t("unknown"), help=hint)


def choice(col, name, hint):
    return col.selectbox(t.fact(name), [None] + list(FACT_OPTIONS[name]), key=FORM_KEYS[name], help=hint,
                         placeholder=t("unknown"),
                         format_func=lambda v: t("unknown") if v is None else t.option(name, v))


with st.form("ask_form"):
    question = st.text_area(t("question"), height=80, key="question_box",
                            placeholder=t("question_example"))
    c1, c2, c3 = st.columns(3)
    facts = {"days_since_delivery": days(c1, "days_since_delivery", t("help_delivery")),
             "item_condition": choice(c2, "item_condition", t("help_condition")),
             "item_type": choice(c3, "item_type", t("help_type"))}
    with st.expander(t("more"), expanded=bool(missing & {"days_since_purchase", "order_status"})):
        c1, c2 = st.columns(2)
        facts["days_since_purchase"] = days(c1, "days_since_purchase", t("help_purchase"))
        facts["order_status"] = choice(c2, "order_status", t("help_order"))
        catalog = service.article_catalog
        scope = st.selectbox(t("policy"), [None] + sorted(catalog), help=t("help_policy"),
                             format_func=lambda a: t("all_policies") if a is None else f"{a} · {t.title(catalog[a])}")
    submitted = st.form_submit_button(t("submit"), type="primary")

if submitted or st.session_state.pop("auto_submit", False):
    with st.spinner(t("checking")):
        search_text = question_for_search(question, st.session_state.question_lang)
        r = service.ask(search_text, article_id=scope, history=turns, agent_id=agent_id, ticket_id=ticket_id,
                        memory_enabled=st.session_state.get("memory_enabled", True), facts=facts)
    record_request(r)
    st.session_state.last_feedback = None
    if r.status in {"answer", "review", "abstain"}:
        turns.append(ConversationTurn("user", question.strip()))
        bot = ConversationTurn("assistant", r.answer or r.message, source_ids=r.trace.get("rag_chunk_ids", []),
                               topic_ids=r.trace.get("topic_ids", []))
        turns.append(bot)
        details[bot.turn_id] = r
        if search_text != question:
            r.trace["question_as_typed"] = question.strip()
        st.session_state.toast = ("toast_sent", ":material/check_circle:")
        if r.review_kind != "clarify":                  # keep the question and details only while one is missing
            st.session_state.next_form = dict(EMPTY_FORM)
        st.rerun()
    else:
        st.session_state.last_feedback = r
        invalid = r.status == "invalid"
        st.toast(t("toast_not_sent" if invalid else "toast_error"), icon=":material/error:")

fb = st.session_state.get("last_feedback")
if fb is not None:
    if fb.status == "invalid":
        st.warning(t.text(fb.message))
    else:
        st.error(t.text(fb.message))
        st.caption(f"{t('request_id')}: {fb.request_id}")
elif latest is not None:
    st.subheader(turns[-2].text)
    show_result(latest)
    show_policy(latest)
    if latest.status == "answer" and latest.request_id not in reported:
        st.button(t("report_wrong"), key="report_wrong", help=t("report_help"), on_click=report_wrong, args=(latest.request_id,))
    with st.expander(t("technical")):
        if "question_as_typed" in latest.trace:
            st.caption(f"{t('understood')}: {latest.trace['original_question']}")
        st.json(latest.trace, expanded=1)

if len(turns) > 2:
    with st.expander(t("earlier", n=len(turns) // 2 - 1)):
        for i in range(len(turns) - 4, -1, -2):
            st.markdown(f"**{turns[i].text}**")
            show_result(details[turns[i + 1].turn_id])
            st.divider()

# ------------------------------------------------------------------ saved notes: explicit memory write (Ch12 §12.56)
saved_notes = [(scope_type, m) for scope_type, scope_id in (("agent", agent_id), ("ticket", ticket_id))
               for m in store.list_for_scope(scope_type, scope_id)]
with st.expander(t("notes", n=len(saved_notes)), expanded="mem_feedback" in st.session_state):
    st.caption(t("notes_help"))
    st.toggle(t("use_notes"), value=True, key="memory_enabled")
    for scope_type, m in saved_notes:
        c1, c2 = st.columns([5, 1])
        c1.markdown(f"{m.text}  \n:gray[{t(NOTE_TYPES[m.memory_type])}, {t('all_my_tickets') if scope_type == 'agent' else ticket_id}]")
        if c2.button(t("delete"), key=f"del_{m.memory_id}"):
            store.delete(m.memory_id)
            st.rerun()
    with st.form("memory_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        mtype = c1.selectbox(t("type"), list(NOTE_TYPES), format_func=lambda k: t(NOTE_TYPES[k]), key="mem_type")
        where = c2.radio(t("scope"), ["agent", "ticket"], horizontal=True, key="mem_scope",
                         format_func=lambda s: t("scope_agent") if s == "agent" else f"{t('scope_ticket')} ({ticket_id})")
        text = st.text_input(t("new_note"), key="mem_text",
                             placeholder=t("note_example"))
        temporary = st.checkbox(t("temporary"), key="mem_temp")
        saved = st.form_submit_button(t("save_note"))
    if saved:
        try:
            gloss = question_for_search(text, st.session_state.question_lang)
            if gloss != text and mtype == "preference" and "gạch đầu dòng" in text.lower():
                text = f"{text.strip()} (bullet points)"          # the English word the formatter looks for
            decision = write_policy(text, mtype, explicit=True, temporary=temporary)
            if write_policy(gloss, mtype, explicit=True).action == "ignore":        # e.g. "mật khẩu là ..."
                decision = write_policy(gloss, mtype, explicit=True)
        except ValueError:
            st.session_state.mem_feedback = ("warning", t("note_length"))
        else:
            scope_id = agent_id if where == "agent" else ticket_id
            rec = save_explicit_memory(store, decision, where, scope_id,
                                       importance=0.9 if mtype == "preference" else 0.7)
            if rec is not None:
                st.session_state.mem_feedback = ("success", t("note_saved"))
            elif decision.action == "session_only":
                st.session_state.mem_feedback = ("info", t.text(decision.reason))
            else:
                st.session_state.mem_feedback = ("warning", t.text(decision.reason))
        st.rerun()
    kind_msg = st.session_state.pop("mem_feedback", None)
    if kind_msg:
        getattr(st, kind_msg[0])(kind_msg[1])
