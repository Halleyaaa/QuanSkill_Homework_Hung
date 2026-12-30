"""Record the final exam demo: the real Streamlit app, real clicks, captions overlaid, converted to MP4.

  python demo/record_demo.py <output folder>
Needs: pip install playwright imageio-ffmpeg && python -m playwright install chromium
The app runs from a disposable copy, so the missing-file step never touches the project.
"""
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
    Object.assign(el.style, {position:'fixed', top:'10px', left:'316px', right:'16px', zIndex: 999999,
      background:'rgba(15,118,110,0.96)', color:'#fff', font:'600 17px/1.35 system-ui, sans-serif',
      padding:'10px 16px', borderRadius:'10px', boxShadow:'0 4px 14px rgba(0,0,0,.25)'});
    document.body.appendChild(el);
  }
  el.innerHTML = t;
}"""
RETURN = "Customer wants to return a sweater"


def script(page, kb):
    wait = page.wait_for_timeout
    cap = lambda title, text="": page.evaluate(CAPTION_JS, f"{title}<br><span style='font-weight:400'>{text}</span>")
    shot = lambda name: page.screenshot(path=str(SHOTS / f"{name}.png"))

    def show(text, block="start"):
        el = page.get_by_text(text).first
        el.wait_for(timeout=15000)
        el.evaluate("(e, b) => { e.style.scrollMarginTop = '150px'; e.scrollIntoView({block: b, behavior: 'smooth'}); }", block)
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

    page.goto(URL)
    ready()
    cap("ShopNova Support Copilot v1.2.0 · K10 Final Exam, project C1 · Nguyen Tien Viet Hung",
        "Helps a support agent check the policy before replying · 20 fictional policies · no LLM · English and Vietnamese")
    wait(6500); shot("00_start")

    cap("1 · Normal case: the agent asks about a return", "No facts yet, so the app must not guess")
    question(RETURN)
    ask()
    show("Need more information")
    cap("1 · It asks for the missing facts", "KB-001 needs days since delivery, item condition and item type")
    wait(5000); shot("01_clarify")
    cap("1 · The agent fills in the facts: 30 days, unused, regular item", "30 days is the last allowed day")
    facts(30)
    ask()
    show("Draft ready")
    cap("1 · Draft with the policy ID, every condition checked, and the exceptions", "Every sentence is copied from the policy")
    wait(6000); shot("02_draft")
    show("Source [S1]: KB-001", "center")
    cap("1 · Evidence: the exact policy, paragraph and version")
    wait(3000)
    page.get_by_text("Open policy KB-001").click()
    wait(700)
    show("Open policy KB-001")
    cap("1 · The full policy opens here, so the reviewer can check the draft against its source")
    wait(5500); shot("09_policy")

    cap("2 · Difficult case: the same request, one day later (31 days)")
    question(RETURN)
    facts(31)
    ask()
    show("Needs a person's decision")
    cap("2 · No draft: the 30-day condition fails, so a person decides", "The keyword baseline drafts an answer here, which is unsafe")
    wait(6500); shot("03_decision")

    cap("3 · Not covered by any policy")
    question("Can the customer pay in monthly instalments?")
    ask()
    page.get_by_role("heading", name="monthly instalments").wait_for(timeout=15000)
    show("No matching policy")
    cap("3 · No policy covers instalments, so the app does not answer", "The agent is told to escalate or rephrase")
    wait(5000); shot("04_not_covered")

    cap("4 · A real failure from the held-out test (T11)")
    question("Customer received an unopened regular lamp 14 days ago and wants to send it back")
    ask()
    page.get_by_role("heading", name="unopened regular lamp").wait_for(timeout=15000)
    wait(900)
    show("No matching policy")
    cap("4 · Failure left visible: this return is allowed, but the app abstains",
        "It knows 'send back', not 'send it back'. Safe, but the agent must search by hand")
    wait(7500); shot("05_failure")

    cap("5 · Vietnamese: the globe menu changes the page, and questions can be typed in Vietnamese")
    menu = page.get_by_test_id("stPopover").get_by_role("button")
    menu.scroll_into_view_if_needed(); menu.click()
    wait(1200)
    page.get_by_role("radiogroup", name="Display language").get_by_text("Tiếng Việt").click()
    page.get_by_text("Kiểm tra chính sách cho phép gì").wait_for(timeout=15000)
    wait(1500)
    page.keyboard.press("Escape")
    box = page.get_by_label("Khách muốn gì?")
    box.click()
    box.press_sequentially("Khách muốn trả áo thường chưa dùng, nhận 31 ngày trước", delay=35)
    page.get_by_role("button", name="Kiểm tra chính sách").click()
    page.get_by_role("heading", name="nhận 31 ngày trước").wait_for(timeout=15000)
    cap("5 · The details are read from the Vietnamese question, and the same rule applies", "A notification confirms that the question was sent")
    show("không cho phép rõ ràng")
    wait(600); shot("08_vietnamese")
    wait(5500)

    page.goto(URL)
    ready()
    cap("6 · Recovery check (simulation on a copy): the policy file is renamed, then the page is reloaded")
    wait(3500)
    kb.rename(kb.with_suffix(".renamed"))
    page.reload()
    page.get_by_text("currently unavailable").wait_for(timeout=30000)
    cap("6 · Policy file missing: a clear error, no invented answer")
    wait(5000); shot("06_missing_file")
    kb.with_suffix(".renamed").rename(kb)
    page.reload()
    ready()
    cap("6 · File restored, page reloaded: the same request again", "The day-30 example button enters the same request and details")
    wait(2500)
    page.get_by_role("button", name="Return on day 30").click()
    show("Draft ready")
    cap("6 · Same draft and same policy as before the fault")
    wait(5000); shot("07_restored")
    cap("Held-out test, 30 cases: candidate 26/30, keyword baseline 15/30 · unsafe drafts 0 vs 13",
        "Decision: limited pilot, with a person checking every draft · code: Final Exam/shopnova_support_copilot")
    wait(8000)


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        copy = Path(tmp) / "app"
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns("__pycache__", ".venv", "memory", "events", "docs", "eval"))
        server = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "app.py", "--server.port", str(PORT),
                                   "--server.headless", "true", "--browser.gatherUsageStats", "false"], cwd=copy,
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
                    script(page, copy / "data/knowledge_articles.jsonl")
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
