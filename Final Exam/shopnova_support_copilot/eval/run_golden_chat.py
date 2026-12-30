"""Regression check of the ready-made chatbot questions, in both languages:  python eval/run_golden_chat.py
Exit 0 when every case passes, apart from those marked known_miss. The questions were written by the author of the app
together with the feature, so the result says "still works", not "this accurate on new questions"."""
import logging
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from copilot.chat import load_golden, next_request, pending_from  # noqa: E402
from copilot.factory import build_service  # noqa: E402
from copilot.language import Display, question_for_search  # noqa: E402
from copilot.schemas import ConversationTurn  # noqa: E402

KIND = {"answer": "answer", "abstain": "none", "invalid": "refuse", "error": "error"}


def check(case, service, language):
    """Problems of one case, including its follow-up messages."""
    show, history, pending, problems = Display("vi"), [], None, []
    for step in [case, *case.get("then", [])]:
        text = step["q"] if language == "vi" else step["q_en"]
        question, facts = next_request(question_for_search(text), pending, service.policies)
        r = service.ask(question, facts=facts, history=history)
        got = r.review_kind if r.status == "review" else KIND[r.status]
        policy = r.sources[0].label.split(" · ")[0] if r.sources else None
        reply = show.policy_text(r.answer) if r.status == "answer" else show.message(r)
        if got != step["expect"]:
            problems.append(f"expected {step['expect']}, got {got} {policy or ''}")
        elif "policy" in step and policy != step["policy"]:
            problems.append(f"expected {step['policy']}, got {policy}")
        problems += [f"missing: {p}" for p in step.get("must", []) if not re.search(p, reply, re.I)]
        problems += [f"forbidden: {p}" for p in step.get("not", []) if re.search(p, reply, re.I)]
        if r.status in {"answer", "review", "abstain"}:
            history += [ConversationTurn("user", text), ConversationTurn("assistant", reply, topic_ids=r.trace.get("topic_ids", []))]
        pending = pending_from(r, facts)
    return problems


def main():
    logging.disable(logging.CRITICAL)
    service = build_service(memory_path=Path(tempfile.mkdtemp()) / "m.json")
    cases, bad = load_golden()["cases"], 0
    for language in ("vi", "en"):
        failed = {c["id"]: p for c in cases if (p := check(c, service, language))}
        print(f"{language}: {len(cases) - len(failed)}/{len(cases)} passed")
        for c in cases:
            if c["id"] in failed:
                known = language in c.get("known_miss", [])
                bad += not known
                print("  KNOWN" if known else "  FAIL ", c["id"], "|", c["q" if language == "vi" else "q_en"], "|", "; ".join(failed[c["id"]]))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
