"""ShopNova Support Copilot — thin Streamlit page (Chapter 11) with controlled memory (Chapter 12)
and case checks against policy conditions (final exam, project C1). Accounts, policies and notes are in a database. English and Vietnamese.

Run:  python -m streamlit run app.py
Pages: Question (form), Answer (latest result), Chatbot, Notes. They only render and collect input; all product rules live in
src/copilot/service.py. Question and Chatbot share one conversation per ticket.
"""
import json
import logging
import re
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from copilot import auth_page  # noqa: E402
from copilot.chat import load_golden, next_request, pending_from  # noqa: E402
from copilot.accounts import Accounts  # noqa: E402
from copilot.database import Database, DatabaseError  # noqa: E402
from copilot.factory import ROOT as PROJECT, build_service, load_config  # noqa: E402
from copilot.kb_backend import load_policies  # noqa: E402
from copilot.language import LANGUAGES, Display, question_for_search  # noqa: E402
from copilot.look import LOOK, SIGNATURE  # noqa: E402
from copilot.memory import save_explicit_memory, write_policy  # noqa: E402
from copilot.monitoring import load_events, open_reports, record, record_request  # noqa: E402
from copilot.policy_checks import FACT_OPTIONS  # noqa: E402
from copilot.schemas import ConversationTurn, clean_text  # noqa: E402
from copilot.storage import SQLMemoryStore, differences, load_policies_from_db, load_tickets  # noqa: E402
from copilot.theme_toggle import theme_toggle  # noqa: E402

logging.basicConfig(level=logging.INFO)
st.set_page_config(page_title="ShopNova Support Copilot", layout="centered")


@st.cache_resource(max_entries=1, show_spinner="Loading policies...")
def get_service(policies_json: str, config: str, database: str):
    """Rebuilt only when a policy, the configuration or the database changes."""
    return build_service(policies=json.loads(policies_json), store=SQLMemoryStore(Database(json.loads(database))))


# Streamlit can forget a menu choice when the page changes, so the language and the ticket are remembered here.
KEPT = ("ui_lang", "question_lang", "ticket_id")
for name, value in st.session_state.get("kept_choices", {}).items():
    if name not in st.session_state:
        st.session_state[name] = value
# The language is kept in the address (?lang=vi), so it survives a reload and can be shared as a link.
if "ui_lang" not in st.session_state:
    st.session_state.ui_lang = st.query_params.get("lang") if st.query_params.get("lang") in LANGUAGES else "en"
t = Display(st.session_state.ui_lang)
STYLE = """
/* notifications at the bottom right, above the chat box so they do not cover its send button */
[data-testid='stToastContainer']{top:auto !important;bottom:1.5rem !important;right:1.5rem !important;}
body:has([data-testid='stChatInput']) [data-testid='stToastContainer']{bottom:8rem !important;}
@media (max-width:640px){[data-testid='stToastContainer']{right:0 !important;}[data-testid='stToast']{max-width:calc(100vw - 2rem);}}
/* easy to click and tap: 44 px for controls, 24 px for the small help icons */
[data-testid='stSidebarNavLink'],[data-testid='stMain'] button[data-testid^='stBaseButton'],[data-testid='stSidebar'] [data-testid^='stBaseButton-sec'],
[data-testid='stPopoverButton'],[data-testid='stExpander'] summary{min-height:44px;}
[data-testid='stTooltipIcon'] button:not([data-testid='stPopoverButton'],[data-testid^='stBaseButton']),[data-testid='stTooltipHoverTarget']:has(>svg){min-width:24px;min-height:24px;justify-content:center;}
[data-testid='stTextInput'] button,[data-testid='stToast'] button{min-width:24px;min-height:24px;}
/* less empty space above the title */
[data-testid='stMainBlockContainer']{padding-top:3.5rem;}
/* a result such as "Not met" stays on one line; ready-made questions read as a list */
[data-testid='stTable'] :is(td,th):last-child,[data-testid='stTable'] :is(td,th):last-child *{white-space:nowrap;}
[class*='st-key-ready_'] button,[class*='st-key-ready_'] button *{justify-content:flex-start;text-align:left;}
/* small grey text dark enough to read: at least 4.5:1 */
[data-testid='stCaptionContainer']{color:inherit;opacity:.75;}
/* the sun and moon switch presses Streamlit's own theme menu, which stays out of sight */
[data-testid='stMainMenu'],[data-testid='stMainMenuPopover'],[data-testid='stStatusWidget']{display:none !important;}
/* From dark to light: the light page lies on black under a very wide round mask that grows from the sun, so each spot goes from 0 to 100%
brightness, the near ones first. --nova-r is the front of the light. The dark page, with its white text, leaves just behind the front. */
@keyframes nova-day{to{--nova-p:1;}}
::view-transition{background:#000;}
::view-transition-old(root),::view-transition-new(root){--nova-r:calc(var(--nova-p) * 2.4 * var(--nova-reach));animation:nova-day 2s linear both;mix-blend-mode:normal;}
::view-transition-new(root){mask-image:radial-gradient(circle at var(--nova-x) var(--nova-y),#000 calc(var(--nova-r) - 1.4 * var(--nova-reach)),transparent var(--nova-r));}
::view-transition-old(root){z-index:1;
mask-image:radial-gradient(circle at var(--nova-x) var(--nova-y),transparent calc(var(--nova-r) - .3 * var(--nova-reach)),#000 var(--nova-r));}
::view-transition-group(nova-switch){z-index:2;}
.st-key-theme_toggle{view-transition-name:nova-switch;}
::view-transition-old(nova-switch){display:none;}::view-transition-new(nova-switch){animation:none;}
.nova-busy *{user-select:none !important;}
/* a few faint stars at night */
.nova-dark [data-testid='stApp']{background-image:radial-gradient(1px 1px at 12% 18%,#FFF9,transparent),radial-gradient(1px 1px at 83% 12%,#FFF8,transparent),
radial-gradient(1.5px 1.5px at 92% 58%,#FFF7,transparent),radial-gradient(1px 1px at 30% 86%,#FFF7,transparent),radial-gradient(1px 1px at 68% 92%,#FFF8,transparent),radial-gradient(1.5px 1.5px at 55% 6%,#FFF6,transparent);}
/* a long ticket title ends with "…" instead of a cut letter */
[data-testid='stSelectbox'] input{text-overflow:ellipsis;}
/* deleting is red, so it does not look like the normal main button */
:is([class*='st-key-del_'],.st-key-clear_conv) button{background:#B42318;border-color:#B42318;}
:is([class*='st-key-del_'],.st-key-clear_conv) button:hover{background:#912018;border-color:#912018;}
"""
st.html(f"<style>{SIGNATURE}</style>")
st.html(f"<style>{LOOK}{STYLE}</style>")
# Screen readers and browser translation need the real page language.
st.html(f"<script>document.documentElement.lang = '{st.session_state.ui_lang}'</script>", unsafe_allow_javascript=True)

try:
    CFG = load_config()
    db = Database.open()
    policies, translations = load_policies_from_db(db)
    tickets = load_tickets(db)
    if not policies or not tickets:
        raise DatabaseError("The database has no policies or tickets")
    service = get_service(json.dumps(policies), json.dumps(CFG), json.dumps(db.config))
except Exception as exc:  # startup guard: a clear message instead of a stack trace
    logging.getLogger("shopnova.ui").warning("Startup failed: %s", type(exc).__name__)
    st.error(t("unavailable"))
    st.stop()
t = Display(st.session_state.ui_lang, translations)

store = service.memory_store
NOTE_TYPES = {"preference": "preference", "troubleshooting_attempt": "troubleshooting_attempt",
              "user_claim": "user_claim", "decision": "decision_note"}
FORM_KEYS = {"days_since_delivery": "f_delivery", "days_since_purchase": "f_purchase", "item_condition": "f_condition",
             "item_type": "f_type", "order_status": "f_order"}
EMPTY_FORM = {"question_box": "", **{k: None for k in FORM_KEYS.values()}}
KNOWN = {"item_condition": "unused", "item_type": "regular"}
EXAMPLES = [("ex_30", "ex_sweater", {**KNOWN, "days_since_delivery": 30}), ("ex_31", "ex_sweater", {**KNOWN, "days_since_delivery": 31}),
            ("ex_missing", "ex_sweater", {}), ("ex_none", "ex_instalments", {})]


MAX_HEADING = 120


def plain(text: str) -> str:
    """Typed text is shown as it was typed: no pictures, links or formatting from another person's note or a pasted message."""
    return re.sub(r"([\\`*_\[\]<>$~#:&|])", r"\\\1", " ".join(text.split()))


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
    saved = record("wrong_draft", request_id, username=st.session_state.user["username"])
    st.session_state.toast = ("toast_reported", ":material/flag:") if saved else ("db_error", ":material/error:")


def show_reply(d):
    """What to do, and the draft if there is one."""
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
        st.caption(plain(note))


def show_evidence(d):
    """The conditions, the exceptions and the source."""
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


# ------------------------------------------------------------------ asking, shared by the Question page and the chatbot
def ask(typed: str, search_text: str, facts: dict, scope: str | None = None):
    """Send one question. A usable result joins the conversation of this ticket; a refused one is only shown, never kept."""
    typed = clean_text(typed).strip()
    with st.spinner(t("checking")):
        r = service.ask(search_text, typed=typed, article_id=scope, history=turns, agent_id=agent_id, ticket_id=ticket_id,
                        memory_enabled=st.session_state.get("use_notes", True), facts=facts)
    record_request(r, agent_id)
    st.session_state.last_feedback = None
    if r.status in {"answer", "review", "abstain"}:
        turns.append(ConversationTurn("user", typed))
        bot = ConversationTurn("assistant", r.answer or r.message, source_ids=r.trace.get("rag_chunk_ids", []),
                               topic_ids=r.trace.get("topic_ids", []))
        turns.append(bot)
        details[bot.turn_id] = r
        if search_text != typed:
            r.trace["question_as_typed"] = typed
        st.session_state.setdefault("pending", {})[bot.turn_id] = pending_from(r, facts)
        st.session_state.toast = ("toast_sent", ":material/check_circle:")
    else:
        st.session_state.last_feedback = r
        st.toast(t("toast_not_sent" if r.status == "invalid" else "toast_error"), icon=":material/error:")
    return r


def show_feedback():
    fb = st.session_state.get("last_feedback")
    if fb is not None and fb.status == "invalid":
        st.warning(t.text(fb.message))
    elif fb is not None:
        st.error(t.text(fb.message))
        st.caption(f"{t('request_id')}: {fb.request_id}")


def show_report_button(d):
    if d.status == "answer" and d.request_id not in reported:
        st.button(t("report_wrong"), key="report_wrong", help=t("report_help"), on_click=report_wrong, args=(d.request_id,))


def days(col, name, hint=None, key=None):
    return col.number_input(t.fact(name), 0, 3650, None, 1, key=key or FORM_KEYS[name], placeholder=t("unknown"), help=hint)


def choice(col, name, hint=None, key=None):
    return col.selectbox(t.fact(name), [None] + list(FACT_OPTIONS[name]), key=key or FORM_KEYS[name], help=hint,
                         placeholder=t("unknown"),
                         format_func=lambda v: t("unknown") if v is None else t.option(name, v))


# ------------------------------------------------------------------ pages
def question_page():
    st.header(t("page_question"))
    st.markdown(t("intro"))
    with st.expander(t("help_title"), expanded=not turns):
        st.markdown(t("help_steps"))
        st.markdown(f"**{t('try')}**")
        for col, (label, text, example_facts) in zip(st.columns(len(EXAMPLES)), EXAMPLES):
            col.button(t(label), key=label, on_click=run_example, args=(t(text), example_facts), width="stretch")
    # Streamlit forgets the fields when another page opens. They come back only while a detail is missing.
    for key, value in st.session_state.get("kept_form", {}).items():
        if key not in st.session_state:
            st.session_state[key] = value
    with st.form("ask_form"):
        question = st.text_area(t("question"), height=80, key="question_box", max_chars=service.max_question_characters, placeholder=t("question_example"))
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
        r = ask(question.strip(), question_for_search(question, st.session_state.question_lang), facts, scope)
        if st.session_state.last_feedback is None:
            form = {"question_box": question, **{FORM_KEYS[k]: v for k, v in facts.items()}}
            st.session_state.kept_form = form if r.review_kind == "clarify" else dict(EMPTY_FORM)
            st.switch_page(ANSWER)
    show_feedback()


def answer_page():
    if latest is None:
        st.header(t("page_answer"))
        st.info(t("no_answer"))
        if st.button(t("go_ask"), key="go_ask", type="primary"):
            st.switch_page(QUESTION)
        return
    asked = turns[-2].text
    st.header(plain(asked if len(asked) <= MAX_HEADING else asked[:MAX_HEADING].rstrip() + "…"))
    if len(asked) > MAX_HEADING:                        # a long pasted message is not a heading
        st.text(asked)
    show_reply(latest)
    show_evidence(latest)
    show_policy(latest)
    c1, c2 = st.columns(2)
    if c1.button(t("add_details" if missing else "ask_new"), key="ask_new", type="primary", width="stretch"):
        st.switch_page(QUESTION)
    with c2:
        show_report_button(latest)
    with st.expander(t("technical")):
        if "question_as_typed" in latest.trace:
            st.caption(f"{t('understood')}: {latest.trace['original_question']}")
        st.json(latest.trace, expanded=1)
    if len(turns) > 2:
        with st.expander(t("earlier", n=len(turns) // 2 - 1)):
            for i in range(len(turns) - 4, -1, -2):
                st.markdown(f"**{plain(turns[i].text)}**")
                show_reply(details[turns[i + 1].turn_id])
                show_evidence(details[turns[i + 1].turn_id])
                st.divider()


def scroll_chat(key: str, last: bool = False):
    """Move once to the newest question, or to the message at the end of the page. After that only the reader scrolls. `key` makes it run again."""
    target = "const m = document.querySelectorAll(\"[data-testid='stChatMessage']:has([aria-label='Chat message from user'])\"); const e = m[m.length - 1];"
    if last:
        target = "const e = document.querySelector('.st-key-chat_feedback');"
    st.html(f"""<script>/* {key} */ setTimeout(() => {{ {target} if (!e) return; e.style.scrollMarginTop = '4.5rem';
        const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
        e.scrollIntoView({{block: '{'center' if last else 'start'}', behavior: calm ? 'auto' : 'smooth'}}); }}, 500);</script>""", unsafe_allow_javascript=True)


def ask_ready(text: str):
    st.session_state.chat_ready = text


def chat_page():
    st.header(t("page_chat"))
    st.markdown(t("chat_intro"))
    golden, lang = load_golden(), st.session_state.ui_lang
    with st.expander(t("chat_ready"), expanded=not turns):
        topic = st.selectbox(t("chat_topic"), list(golden["topics"]), key="chat_topic",
                             format_func=lambda k: golden["topics"][k][0 if lang == "vi" else 1])
        for c in golden["cases"]:
            if c["id"].startswith(topic + "-") and lang not in c.get("known_miss", []):
                text = c["q" if lang == "vi" else "q_en"]
                st.button(text, key=f"ready_{c['id']}", on_click=ask_ready, args=(text,), width="stretch")
    pending = st.session_state.pending.get(turns[-1].turn_id) if turns else None      # of this ticket, not of another one
    for i in range(0, len(turns), 2):
        with st.container(key=f"qa_{i}", gap=None):          # one card: the question on top, its answer below
            with st.chat_message("user", avatar=":material/person:"):
                st.markdown(f"**{t('chat_question')}**")
                st.text(turns[i].text)
            d = details[turns[i + 1].turn_id]
            with st.chat_message("assistant", avatar=":material/policy:"):
                st.markdown(f"**{t('chat_answer')}**")
                show_reply(d)
                if d.checks or d.sources:
                    with st.expander(t("chat_details")):
                        show_evidence(d)
                if d is latest:
                    show_report_button(d)
                    if pending:
                        with st.form("chat_details_form", clear_on_submit=True):
                            st.caption(t("chat_fill"))
                            columns = st.columns(len(pending["missing"]))
                            given = {name: (days if name.startswith("days_") else choice)(col, name, key=f"chat_{name}")
                                     for col, name in zip(columns, pending["missing"])}
                            if st.form_submit_button(t("chat_send")) and any(v is not None for v in given.values()):
                                typed = "; ".join(f"{t.fact(k)}: {v if k.startswith('days_') else t.option(k, v)}" for k, v in given.items() if v is not None)
                                ask(typed, pending["question"], {**pending["facts"], **given})
                                st.rerun()
    feedback = st.container(key="chat_feedback")
    with feedback:
        show_feedback()
    if turns and st.session_state.get("chat_seen") != turns[-1].turn_id:       # a new reply, or the page was just opened
        st.session_state.chat_seen = turns[-1].turn_id
        scroll_chat(turns[-1].turn_id)
    # In st.bottom the box is pinned, but the page scrolls normally. A plain st.chat_input makes Streamlit pull the page to its end
    # whenever something opens, for example the ready-made questions.
    text = st.bottom.chat_input(t("chat_input"), key="chat_text", max_chars=service.max_question_characters) or st.session_state.pop("chat_ready", None)
    if text:
        question, facts = next_request(question_for_search(text, st.session_state.question_lang), pending, service.policies)
        ask(text.strip(), question, facts)
        if st.session_state.last_feedback is None:
            st.rerun()
        with feedback:
            show_feedback()
        scroll_chat(st.session_state.last_feedback.request_id, last=True)


def notes_page():
    saved_notes = [(scope_type, m) for scope_type, scope_id in (("agent", agent_id), ("ticket", ticket_id))
                   for m in store.list_for_scope(scope_type, scope_id)]
    st.header(t("notes", n=len(saved_notes)))
    st.caption(t("notes_help"))
    st.session_state.use_notes = st.toggle(t("use_notes"), value=st.session_state.get("use_notes", True), key="memory_enabled")
    for scope_type, m in saved_notes:
        c1, c2 = st.columns([5, 1])
        c1.markdown(f"{plain(m.text)}  \n:gray[{t(NOTE_TYPES[m.memory_type])}, {t('all_my_tickets') if scope_type == 'agent' else ticket_id}]")
        with c2.popover(t("delete"), key=f"ask_del_{m.memory_id}"):
            st.markdown(t("delete_sure"))
            if st.button(t("delete_yes"), key=f"del_{m.memory_id}", type="primary"):
                store.delete(m.memory_id)
                st.rerun()
    with st.form("memory_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        mtype = c1.selectbox(t("type"), list(NOTE_TYPES), format_func=lambda k: t(NOTE_TYPES[k]), key="mem_type")
        where = c2.radio(t("scope"), ["agent", "ticket"], horizontal=True, key="mem_scope",
                         format_func=lambda s: t("scope_agent") if s == "agent" else f"{t('scope_ticket')} ({ticket_id})")
        text = st.text_input(t("new_note"), key="mem_text", max_chars=300,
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


QUESTION = st.Page(question_page, title=t("page_question"), url_path="question", icon=":material/edit_note:", default=True)
ANSWER = st.Page(answer_page, title=t("page_answer"), url_path="answer", icon=":material/fact_check:")
CHAT = st.Page(chat_page, title=t("page_chat"), url_path="chatbot", icon=":material/chat:")
NOTES = st.Page(notes_page, title=t("page_notes"), url_path="notes", icon=":material/sticky_note_2:")

# ------------------------------------------------------------------ header, also on the sign-in pages
header = st.container(horizontal=True, wrap=False, horizontal_alignment="distribute", vertical_alignment="center")
header.title("*ShopNova* Support Copilot", width="stretch")
with header:
    theme_toggle(t("dark_mode"))
with header.popover(st.session_state.ui_lang.upper(), icon=":material/language:", help=t("display_language")):
    st.radio(t("display_language"), list(LANGUAGES), key="ui_lang", format_func=LANGUAGES.get)
    st.radio(t("question_language"), ["auto", *LANGUAGES], key="question_lang", help=t("question_language_help"),
             format_func=lambda v: t("auto") if v == "auto" else LANGUAGES[v])
if st.query_params.get("lang", "en") != st.session_state.ui_lang:       # also after a page change, which clears the address
    st.query_params["lang"] = st.session_state.ui_lang

if "user" not in st.session_state:
    st.navigation([QUESTION, ANSWER, CHAT, NOTES], position="hidden")       # keeps the address valid, but runs no page
    st.markdown(t("intro"))
    try:
        auth_page.show(t, Accounts(db))
    except DatabaseError:
        st.error(t("db_error"))
    st.stop()


def sign_out():
    lang = st.session_state.ui_lang
    st.session_state.clear()                            # the next person must not see this agent's questions
    st.session_state.ui_lang = lang
    st.session_state.start_over = True


menu = st.navigation([QUESTION, ANSWER, CHAT, NOTES], position="sidebar", expanded=True)
if st.session_state.pop("start_over", False):             # after a sign-out, the next person starts on the first page
    st.switch_page(QUESTION)

# ------------------------------------------------------------------ sidebar: trusted identity only
with st.sidebar:
    agent_id = st.session_state.user["username"]        # from the sign-in, never from the chat text
    ticket_id = st.selectbox(t("ticket"), list(tickets), format_func=lambda k: f"{k} · {tickets[k]}", key="ticket_id")
    st.caption(tickets[ticket_id])                      # the menu above cuts a long title
    if st.session_state.get("conversations", {}).get((agent_id, ticket_id)):
        with st.popover(t("clear"), key="ask_clear"):
            st.markdown(t("clear_sure"))
            if st.button(t("delete_yes"), key="clear_conv", type="primary"):
                st.session_state.conversations.pop((agent_id, ticket_id), None)
                st.session_state.pop("last_feedback", None)
                st.session_state.pop("kept_form", None)
                st.rerun()
    st.divider()
    st.text(st.session_state.user["full_name"])
    st.button(t("sign_out"), key="sign_out", on_click=sign_out)
    st.caption(t("version", v=CFG["app_version"], n=len(service.policies)))
    changed = differences(policies, load_policies(PROJECT / CFG["kb_path"])) if (PROJECT / CFG["kb_path"]).is_file() else []
    if changed:
        st.warning(t("untested", ids=", ".join(changed)))

# ------------------------------------------------------------------ main page
if "toast" in st.session_state:                         # set by the previous run, just before the page was redrawn
    message, icon = st.session_state.pop("toast")
    st.toast(t(message), icon=icon)

try:
    reported = open_reports(load_events())
except DatabaseError:                                   # without the reports nobody can know whether drafts are stopped
    st.error(t("db_error"))
    st.stop()
if reported:
    st.error(t("stop", ids=", ".join(reported)))

conversations = st.session_state.setdefault("conversations", {})
turns: list[ConversationTurn] = conversations.setdefault((agent_id, ticket_id), [])
details = st.session_state.setdefault("details", {})        # turn_id -> response (sources, notes, trace)
latest = details.get(turns[-1].turn_id) if turns else None
missing = {c["fact"] for c in latest.checks if c["state"] == "missing"} if latest else set()

st.session_state.kept_choices = {name: st.session_state[name] for name in KEPT}
if menu != CHAT:
    st.session_state.pop("chat_seen", None)
try:
    menu.run()
except DatabaseError:
    st.error(t("db_error"))
