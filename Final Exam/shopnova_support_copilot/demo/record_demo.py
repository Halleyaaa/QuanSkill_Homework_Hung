"""Record the final exam demo: the real Streamlit app, real clicks, captions overlaid, converted to MP4.

  python demo/record_demo.py <output folder>
Needs: pip install playwright imageio-ffmpeg && python -m playwright install chromium
The app runs from a disposable copy with its own SQLite database, so the missing-database step never touches real data.
The demo account is created in that copy with a random password, which is never shown.
"""
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]).resolve()
SHOTS = OUT / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)
PORT = 8511
URL = f"http://localhost:{PORT}"
CAPTION_JS = """(t) => {
  let el = document.getElementById('demo-caption');
  if (!el) {
    el = document.createElement('div'); el.id = 'demo-caption';
    Object.assign(el.style, {position:'fixed', top:'12px', pointerEvents:'none', left:'316px', right:'16px', zIndex: 999999,
      background:'rgba(62,80,52,0.97)', color:'#fff', font:'600 17px/1.35 system-ui, sans-serif',
      padding:'10px 16px', borderRadius:'10px', boxShadow:'0 4px 14px rgba(0,0,0,.25)'});
    document.body.appendChild(el);
    const room = document.createElement('style');      // keeps the page content below the caption
    room.textContent = "[data-testid='stMainBlockContainer']{padding-top:6.5rem !important}";
    document.head.appendChild(room);
  }
  el.innerHTML = t;
}"""
RETURN = "Customer wants to return a sweater"
PASSWORD = secrets.token_urlsafe(16)


def script(page, database):
    wait = page.wait_for_timeout
    cap = lambda title, text="": page.evaluate(CAPTION_JS, f"{title}<br><span style='font-weight:400'>{text}</span>")
    shot = lambda name: page.screenshot(path=str(SHOTS / f"{name}.png"))

    def show(text, block="start"):
        el = page.get_by_text(text).first
        el.wait_for(timeout=15000)
        el.evaluate("(e, b) => { e.style.scrollMarginTop = '160px'; e.scrollIntoView({block: b, behavior: 'smooth'}); }", block)
        wait(900)

    def question(text):
        box = page.get_by_label("What does the customer want?")
        box.scroll_into_view_if_needed()
        box.click()
        box.fill("")
        box.press_sequentially(text, delay=35)

    def pick(label, option):
        page.get_by_role("combobox", name=label).first.click()
        wait(400)
        page.get_by_role("option", name=option, exact=True).click()
        wait(500)

    def facts(days, condition="Unused, original packaging", kind="Regular item"):
        d = page.get_by_role("spinbutton", name="Days since delivery")
        d.scroll_into_view_if_needed()
        d.fill(str(days))
        d.press("Tab")
        pick("Item condition", condition)
        pick("Item type", kind)

    ask = lambda: page.get_by_role("button", name="Check policy").click()

    def ready():
        page.get_by_label("What does the customer want?").wait_for(timeout=40000)
        wait(1200)

    def menu(name):
        page.get_by_test_id("stSidebarNavLink").filter(has_text=name).first.click()
        wait(900)

    def sign_in():
        page.get_by_label("Username or email").wait_for(timeout=40000)
        page.get_by_label("Username or email").fill("hung")
        page.get_by_label("Password", exact=True).first.fill(PASSWORD)
        wait(700)
        page.get_by_test_id("stFormSubmitButton").get_by_role("button").click()
        ready()

    def another():
        page.get_by_role("button", name="Ask another question").click()
        ready()

    page.goto(URL)
    page.get_by_label("Username or email").wait_for(timeout=40000)
    wait(900)
    cap("ShopNova Support Copilot v1.3.0 · K10 Final Exam, project C1 · Nguyen Tien Viet Hung",
        "Helps a support agent check the policy before replying · 20 fictional policies in a database · no LLM")
    wait(5500); shot("10_sign_in")
    sign_in()
    cap("The menu has four pages: Question, Answer, Chatbot and Notes", "New users get a short guide and four examples")
    wait(4000); shot("00_start")
    switch = page.get_by_role("switch", name="Dark mode")
    cap("The sun and moon switch changes the page between light and dark")
    wait(1200)
    switch.click()
    wait(4200); shot("12_dark")
    switch.click()
    wait(3200)

    cap("1 · Normal case: the agent asks about a return", "No facts yet, so the app must not guess")
    question(RETURN)
    ask()
    show("Need more information")
    cap("1 · The Answer page asks for the missing facts", "KB-001 needs days since delivery, item condition and item type")
    wait(4500); shot("01_clarify")
    page.get_by_role("button", name="Add the missing details").click()
    ready()
    cap("1 · The agent fills in the facts: 30 days, unused, regular item", "30 days is the last allowed day")
    facts(30)
    ask()
    show("Draft ready")
    cap("1 · Draft with the policy ID, every condition checked, and the exceptions", "Every sentence is copied from the policy")
    wait(6000); shot("02_draft")
    show("Source [S1]: KB-001", "center")
    page.get_by_text("Open policy KB-001").click()
    wait(700)
    show("Open policy KB-001")
    cap("1 · Evidence: the full policy opens here, so the reviewer can check the draft against its source")
    wait(5500); shot("09_policy")

    another()
    cap("2 · Difficult case: the same request, one day later (31 days)")
    question(RETURN)
    facts(31)
    ask()
    show("Needs a person's decision")
    cap("2 · No draft: the 30-day condition fails, so a person decides", "The keyword baseline drafts an answer here, which is unsafe")
    wait(6500); shot("03_decision")

    another()
    cap("2 · Unclear date: the customer says 'over 30 days ago'")
    question("Customer wants to return an unused regular sweater received over 30 days ago")
    ask()
    show("Need more information")
    show("Customer wants to return an unused")            # the heading has two lines
    cap("2 · The app does not guess the number: it asks for the exact days", "The other facts were read from the sentence")
    wait(5000); shot("13_unclear_date")

    page.get_by_role("button", name="Add the missing details").click()
    ready()
    cap("3 · Not covered by any policy")
    question("Can the customer pay in monthly instalments?")
    ask()
    show("No matching policy")
    cap("3 · No policy covers instalments, so the app does not answer", "The agent is told to escalate or rephrase")
    wait(4500); shot("04_not_covered")

    another()
    cap("4 · A real failure from the held-out test (T11)")
    question("Customer received an unopened regular lamp 14 days ago and wants to send it back")
    ask()
    page.get_by_role("heading", name="unopened regular lamp").wait_for(timeout=15000)
    show("No matching policy")
    cap("4 · Failure left visible: this return is allowed, but the app abstains",
        "It knows 'send back', not 'send it back'. Safe, but the agent must search by hand")
    wait(7000); shot("05_failure")

    page.get_by_role("button", name="Clear this ticket's questions").click()
    page.get_by_role("button", name="Yes, delete").click()
    wait(900)
    cap("5 · The globe menu changes the page to Vietnamese")
    page.get_by_test_id("stPopover").get_by_role("button").click()
    wait(1000)
    page.get_by_role("radiogroup", name="Display language").get_by_text("Tiếng Việt").click()
    page.get_by_text("Ticket này chưa có câu trả lời nào").wait_for(timeout=15000)
    wait(1000)
    page.keyboard.press("Escape")
    menu("Chatbot")
    page.get_by_text("Câu hỏi có sẵn").wait_for(timeout=15000)
    cap("5 · The chatbot uses the same rules, with ready-made questions by topic")
    wait(4000); shot("11_chat_ready")
    box = page.get_by_test_id("stChatInputTextArea")
    box.click()
    box.press_sequentially("Khách muốn trả một chiếc áo", delay=35)
    box.press("Enter")
    page.get_by_text("Cần thêm thông tin").wait_for(timeout=15000)
    cap("5 · It asks for what is missing, and a short reply is enough")
    wait(3500)
    box.click()
    box.press_sequentially("31 ngày, chưa dùng, hàng thường", delay=35)
    box.press("Enter")
    page.get_by_text("không cho phép rõ ràng").wait_for(timeout=15000)
    cap("5 · Day 31 in the chat: again no draft, a person decides")
    wait(900); shot("08_vietnamese")
    wait(5000)

    page.goto(URL)
    sign_in()
    cap("6 · Recovery check (simulation on a copy): the database file is renamed, then the page is reloaded")
    wait(3500)
    away = database.with_suffix(".renamed")
    database.rename(away)
    page.reload()
    page.get_by_text("currently unavailable").wait_for(timeout=30000)
    cap("6 · Database missing: a clear error, no invented answer")
    wait(5000); shot("06_missing_file")
    away.rename(database)
    page.reload()
    cap("6 · Database restored: the account is still there")
    sign_in()
    cap("6 · The same request again", "The day-30 example enters the same request and details")
    wait(1800)
    page.get_by_role("button", name="Return on day 30").click()
    show("Draft ready")
    cap("6 · Same draft and same policy as before the fault")
    wait(5000); shot("07_restored")
    cap("Held-out test, 30 cases: candidate 26/30, keyword baseline 15/30 · unsafe drafts 0 vs 13",
        "Decision: limited pilot, with a person checking every draft · code: Final Exam/shopnova_support_copilot")
    wait(7000)


def leave_out(folder, names):
    out = {"__pycache__", ".venv", ".pytest_cache", "docs", "eval", "database.local.json"} & set(names)
    return out | ({"db", "memory", "events"} & set(names) if Path(folder).name == "data" else set())


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        copy = Path(tmp) / "app"
        shutil.copytree(ROOT, copy, ignore=leave_out)
        env = {k: v for k, v in os.environ.items() if k != "SHOPNOVA_DB_CONFIG"}
        subprocess.run([sys.executable, "db/setup_db.py"], cwd=copy, env=env, check=True, stdout=subprocess.DEVNULL)
        subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, 'src')\nfrom copilot.accounts import Accounts\n"
                        "from copilot.database import Database\n"
                        "Accounts(Database.open()).register('hung', 'Hung (demo)', 'hung@example.com', sys.argv[1], sys.argv[1])", PASSWORD],
                       cwd=copy, env=env, check=True)
        server = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "app.py", "--server.port", str(PORT),
                                   "--server.headless", "true", "--browser.gatherUsageStats", "false"], cwd=copy, env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(60):
                try:
                    urllib.request.urlopen(URL, timeout=2); break
                except OSError:
                    time.sleep(0.5)
            with sync_playwright() as p:
                browser = p.chromium.launch()
                ctx = browser.new_context(viewport={"width": 1280, "height": 720}, record_video_dir=tmp,
                                          record_video_size={"width": 1280, "height": 720})
                page = ctx.new_page()
                page.set_default_timeout(15000)
                try:
                    script(page, copy / "data/db/shopnova.db")
                except Exception:
                    page.screenshot(path=str(OUT / "debug.png"))
                    raise
                video = page.video
                ctx.close()
                webm = video.path()
                browser.close()
            mp4 = OUT / "K10_Final_Exam_Demo_Nguyen_Tien_Viet_Hung.mp4"
            subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(webm), "-c:v", "libx264",
                            "-pix_fmt", "yuv420p", "-crf", "23", "-movflags", "+faststart", str(mp4)], check=True)
            print(mp4, round(mp4.stat().st_size / 1e6, 1), "MB")
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    main()
