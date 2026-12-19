"""Record a scripted screen demo of the running Streamlit app (real app, real clicks, captions overlaid)."""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
URL = "http://localhost:8501"

CAPTION_JS = """(t) => {
  let el = document.getElementById('demo-caption');
  if (!el) {
    el = document.createElement('div'); el.id = 'demo-caption';
    Object.assign(el.style, {position:'fixed', top:'10px', left:'316px', right:'16px', zIndex: 999999,
      background:'rgba(15,118,110,0.95)', color:'#fff', font:'600 17px/1.35 system-ui, sans-serif',
      padding:'10px 16px', borderRadius:'10px', boxShadow:'0 4px 14px rgba(0,0,0,.25)'});
    document.body.appendChild(el);
  }
  el.innerHTML = t; el.style.display = t ? 'block' : 'none';
}"""


def run():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1152, "height": 648},
                                  record_video_dir=str(OUT), record_video_size={"width": 1280, "height": 720})
        page = ctx.new_page()
        cap = lambda t: page.evaluate(CAPTION_JS, t)
        wait = page.wait_for_timeout

        def ask(q, expect=None, hold=4500):
            box = page.get_by_label("Question from the ticket")
            box.scroll_into_view_if_needed()
            box.click()
            box.press_sequentially(q, delay=45)
            wait(400)
            page.get_by_role("button", name="Ask copilot").click()
            if expect:
                el = page.get_by_text(expect).last
                el.wait_for(timeout=15000)
                wait(600)
                el.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'smooth'})")
            wait(hold)

        def open_last(label, hold=4000):
            el = page.get_by_text(label, exact=False).last
            el.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'smooth'})")
            wait(700)
            el.click()
            wait(hold)

        def pick(label, option):
            page.get_by_label(label).first.click()
            wait(500)
            page.get_by_role("option", name=option).click()
            wait(1200)

        def save_memory(type_label, scope_text, text, expect):
            box = page.get_by_label("What should be remembered?")
            box.scroll_into_view_if_needed()
            pick("Type", type_label)
            page.get_by_text(scope_text).click()
            box.click()
            box.press_sequentially(text, delay=40)
            wait(400)
            page.get_by_role("button", name="Save memory").click()
            el = page.get_by_text(expect).last
            el.wait_for(timeout=15000)
            el.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'smooth'})")
            wait(4000)

        page.goto(URL)
        page.get_by_label("Question from the ticket").wait_for(timeout=30000)
        wait(1500)
        cap("ShopNova Support Copilot · K10 homework, Chapters 11 + 12 · Nguyen Tien Viet Hung<br>"
            "<span style='font-weight:400'>Synthetic ShopNova KB (9 approved articles) · extractive answers, no LLM · local CPU</span>")
        wait(6500)

        cap("1 · Ch11 status ANSWER: grounded in an approved article, with citation and source")
        ask("How long does a card refund take?", expect="5 to 10 business days")
        open_last("Inspect sources (1)")

        cap("2 · Ch12 continuity: the follow-up is rewritten with the topic of the previous answer (original kept)")
        ask("What about e-wallet?", expect="Follow-up rewritten for retrieval", hold=7000)

        cap("3 · Ch11 status ABSTAIN: out-of-scope question, threshold τ = 0.20 chosen on a dev set")
        ask("What is the weather in Hanoi today?", expect="could not find enough evidence", hold=5000)

        cap("4 · Ch11 status INVALID: a card number is rejected before the backend is called")
        ask("Customer says card 4111 1111 1111 1111 was charged twice", expect="Please remove the card number", hold=5000)

        cap("5 · Ch11 status ERROR: backend failure → safe message + request ID (no stack trace)")
        ask("simulate failure", expect="could not complete this request", hold=5000)

        cap("6 · Ch12 explicit memory write: the agent saves a format preference (scope: agent)")
        save_memory("Preference", "Me (all my tickets)", "Answer in bullet points", "Saved preference")
        cap("6 · The preference changes the FORMAT only; facts still come from the KB")
        ask("Is express delivery free?", expect="Express delivery costs", hold=5500)

        cap("7 · Ticket memory (Track C): what the customer already tried, shown as a note, not as evidence")
        save_memory("Tried already", "This ticket (TCK-1042)",
                    "Customer already tried the password reset link; it expired", "Saved tried already")
        ask("Customer cannot log in, how does the password reset work?", expect="Already tried on this ticket", hold=6500)

        cap("8 · Write policy: text with a payment card number is never saved to memory")
        save_memory("Customer claim", "This ticket (TCK-1042)", "Customer card 4111 1111 1111 1111 was charged",
                    "Not saved: contains a payment card number")

        cap("9 · Isolation: another signed-in agent cannot see Hung's preference (separate scope and session)")
        page.get_by_label("Signed-in agent (simulated login)").first.scroll_into_view_if_needed()
        pick("Signed-in agent (simulated login)", "Mai (Tier-1)")
        wait(3500)
        ask("Is express delivery free?", expect="Express delivery costs", hold=5500)

        cap("10 · Clearing the conversation is session-only: persistent memory stays in the inspector")
        pick("Signed-in agent (simulated login)", "Hung (Tier-1)")
        wait(3500)
        page.get_by_role("button", name="Clear conversation (session only)").click()
        wait(5500)

        cap("Evidence: 22 automated tests pass · held-out test: 9/12 answered from the right article, 6/6 out-of-scope "
            "abstained, 0 wrong-article answers<br><span style='font-weight:400'>Code and report: "
            "github.com/Halleyaaa/QuanSkill_HomeWork_Hung → W9_W10</span>")
        wait(8000)
        video = page.video
        ctx.close()
        browser.close()
        print(video.path())


if __name__ == "__main__":
    run()
