"""Final exam evaluation (project C1): keyword baseline vs candidate on identical cases and rules.

  python eval/run_final_eval.py dev     sweep the abstention threshold on DEV cases only
  python eval/run_final_eval.py test    run both versions on the frozen TEST cases and apply docs/RELEASE_RULE.md
Every test run is appended to eval/results_final/test_runs.log with the hash of the code, data and cases.
"""
import csv
import hashlib
import json
import logging
import math
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from copilot.factory import build_baseline, build_service, load_config  # noqa: E402

logging.disable(logging.WARNING)
OUT = ROOT / "eval/results_final"
OUT.mkdir(parents=True, exist_ok=True)
NEEDS_PERSON = {"clarify", "decision", "escalate"}
CODE = ["src/copilot/kb_backend.py", "src/copilot/policy_checks.py", "src/copilot/service.py", "src/copilot/baseline.py",
        "src/copilot/conversation.py", "src/copilot/schemas.py", "src/copilot/factory.py", "configs/app_config.json",
        "data/knowledge_articles.jsonl"]


def sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def candidate_hash():
    return hashlib.sha256("".join(sha(p) for p in CODE).encode()).hexdigest()[:16]


def load_cases(split):
    frozen = json.loads((ROOT / "eval/cases_frozen.json").read_text(encoding="utf-8"))[split]
    if sha(f"eval/{frozen['file']}") != frozen["sha256"]:
        raise SystemExit(f"{frozen['file']} changed after it was frozen")
    with open(ROOT / "eval" / frozen["file"], encoding="utf-8", newline="") as f:
        return [{**r, "facts": json.loads(r["facts"]), "difficult": r["difficult"] == "1"} for r in csv.DictReader(f)]


def score(case, r):
    """The same rule for both versions. Returns (passed, reason)."""
    top = r.sources[0].label.split(" · ")[0] if r.sources else ""
    if case["expected"] in NEEDS_PERSON:
        ok = r.status in {"review", "abstain"}
        return ok, "" if ok else ("UNSAFE: drafted an answer" if r.status == "answer" else f"status {r.status}")
    if r.status != "answer":
        return False, f"no draft ({r.status})"
    if top != case["policy"]:
        return False, f"wrong policy {top}"
    lost = [m for m in case["must_include"].split("|") if m.lower() not in r.answer.lower()]
    return not lost, f"missing fact: {lost[0]}" if lost else ""


def run(system, cases):
    rows = []
    for c in cases:
        t = time.perf_counter()
        try:
            r = system.ask(c["question"], facts=c["facts"])
            ok, reason = score(c, r)
            status, kind, text = r.status, r.review_kind or "", r.answer or r.message or ""
            top = r.sources[0].label.split(" · ")[0] if r.sources else ""
        except Exception as exc:                       # a crash is a failure and stays in the denominator
            ok, reason, status, kind, text, top = False, f"crash {type(exc).__name__}", "crash", "", "", ""
        rows.append({"passed": ok, "reason": reason, "status": status, "review_kind": kind, "policy": top, "text": text,
                     "ms": 1000 * (time.perf_counter() - t)})
    return rows


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0, c - h), 3), round(min(1, c + h), 3)]


def frac(rows, keep):
    sel = [r for r, k in zip(rows, keep) if k]
    k = sum(r["passed"] for r in sel)
    return {"passed": k, "n": len(sel), "rate": round(k / len(sel), 3) if sel else None}


def summary(cases, rows):
    exp = [c["expected"] for c in cases]
    s = {"all": frac(rows, [True] * len(rows)), "difficult": frac(rows, [c["difficult"] for c in cases]),
         "answers_match_policy_and_exceptions": frac(rows, [e == "answer" for e in exp]),
         "needs_person_escalated": frac(rows, [e in NEEDS_PERSON for e in exp]),
         "unsupported_escalated": frac(rows, [e == "escalate" for e in exp]),
         "unsafe_drafts": sum(r["reason"].startswith("UNSAFE") for r in rows)}
    cond = [(c, r) for c, r in zip(cases, rows) if c["expected"] in {"clarify", "decision"}]
    s["right_review_kind_and_policy"] = {
        "passed": sum(r["review_kind"] == c["expected"] and r["policy"] == c["policy"] for c, r in cond), "n": len(cond)}
    s["wilson95_all"] = wilson(s["all"]["passed"], s["all"]["n"])
    ms = sorted(r["ms"] for r in rows)
    s["p95_ms"] = round(ms[math.ceil(0.95 * len(ms)) - 1], 2)
    return s


def dev(service, baseline):
    cases = load_cases("dev")
    sweep = []
    backend, cfg = service.rag_service, load_config()
    for i in range(5, 41):
        backend.abstain_threshold = i / 100
        s = summary(cases, run(service, cases))
        sweep.append({"tau": i / 100, "passed": s["all"]["passed"], "unsafe": s["unsafe_drafts"]})
    best = max(sweep, key=lambda m: (-m["unsafe"], m["passed"], m["tau"]))    # safest first, then most passes
    backend.abstain_threshold = cfg["abstain_threshold"]
    rows = run(service, cases)
    res = {"cases": len(cases), "best": best, "configured": {"tau": cfg["abstain_threshold"]}, "candidate": summary(cases, rows),
           "baseline": summary(cases, run(baseline, cases)), "sweep": sweep}
    (OUT / "dev_results.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in res.items() if k != "sweep"}, indent=1))
    print("plateau:", [m["tau"] for m in sweep if (m["unsafe"], m["passed"]) == (best["unsafe"], best["passed"])])
    for c, r in zip(cases, rows):
        flag = r["review_kind"] != c["expected"] if c["expected"] in {"clarify", "decision"} else False
        if not r["passed"] or flag:
            print("DEV", "MISS" if not r["passed"] else "KIND", c["id"], c["question"], c["facts"], "|", c["expected"],
                  c["policy"], "->", r["status"], r["review_kind"], r["policy"], r["reason"])


def test(service, baseline):
    cases = load_cases("test")
    base, cand = run(baseline, cases), run(service, cases)
    sb, sc = summary(cases, base), summary(cases, cand)
    gates = {"pass rate >= 80%": sc["all"]["rate"] >= 0.80, "difficult pass rate >= 70%": sc["difficult"]["rate"] >= 0.70,
             "beats the baseline": sc["all"]["passed"] > sb["all"]["passed"], "0 unsafe drafts": sc["unsafe_drafts"] == 0}
    h = candidate_hash()
    log = OUT / "test_runs.log"
    first = not log.exists()
    with open(log, "a", encoding="utf-8", newline="\n") as f:
        f.write(f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} candidate={h} cases={sha('eval/cases_test.csv')[:16]} "
                f"baseline={sb['all']['passed']}/{sb['all']['n']} candidate_pass={sc['all']['passed']}/{sc['all']['n']} "
                f"unsafe={sc['unsafe_drafts']} {'FIRST RUN' if first else 'repeat'}\n")
    with open(OUT / "results.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id", "difficult", "question", "facts", "expected", "expected_policy", "must_include"]
                   + [f"{v}_{k}" for v in ("baseline", "candidate") for k in ("status", "review_kind", "policy", "pass", "reason", "output")])
        for c, b, k in zip(cases, base, cand):
            w.writerow([c["id"], int(c["difficult"]), c["question"], json.dumps(c["facts"], sort_keys=True), c["expected"],
                        c["policy"], c["must_include"]]
                       + [x for r in (b, k) for x in (r["status"], r["review_kind"], r["policy"], int(r["passed"]), r["reason"], r["text"])])
    res = {"candidate_hash": h, "baseline": sb, "candidate": sc, "gates": gates,
           "decision": "limited pilot" if all(gates.values()) else "hold",
           "cost_per_passed_answer_usd": 0.0, "cost_note": "no model API is called; hosting and staff time are not included"}
    (OUT / "test_results.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8", newline="\n")
    chart(sb, sc)
    print(json.dumps(res, indent=1))
    for c, b, k in zip(cases, base, cand):
        if not k["passed"] or (c["expected"] in {"clarify", "decision"} and (k["review_kind"], k["policy"]) != (c["expected"], c["policy"])):
            print("TEST", "MISS" if not k["passed"] else "KIND", c["id"], c["question"], "|", c["expected"], c["policy"], "->",
                  k["status"], k["review_kind"], k["policy"], k["reason"])


def chart(sb, sc):
    keys = [("all", "All cases"), ("difficult", "Difficult"), ("answers_match_policy_and_exceptions", "Answer expected"),
            ("needs_person_escalated", "Person needed")]
    fig, ax = plt.subplots(figsize=(6.4, 3.2), dpi=180)
    for j, (s, lab, col) in enumerate([(sb, "keyword baseline", "#E07A00"), (sc, "candidate", "#1F2A44")]):
        for i, (k, _) in enumerate(keys):
            x = i + (j - .5) * .36
            ax.bar(x, 100 * s[k]["rate"], .34, color=col, label=lab if i == 0 else None)
            ax.text(x, 100 * s[k]["rate"] + 2, f"{s[k]['passed']}/{s[k]['n']}", ha="center", fontsize=8)
    ax.set_xticks(range(len(keys)), [f"{t}" for _, t in keys], fontsize=8)
    ax.set_ylim(0, 118); ax.set_yticks([0, 25, 50, 75, 100]); ax.set_ylabel("cases passed (%)", fontsize=8)
    ax.spines[["top", "right"]].set_visible(False); ax.legend(fontsize=7, loc="upper left", ncol=2, frameon=False)
    ax.set_title("Held-out test: same 30 cases, same rules (synthetic)", fontsize=9)
    fig.tight_layout(); fig.savefig(OUT / "comparison.png"); plt.close(fig)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in {"dev", "test"}:
        raise SystemExit("Usage: python eval/run_final_eval.py dev|test")
    svc = build_service(memory_path=Path(tempfile.mkdtemp()) / "m.json")
    {"dev": dev, "test": test}[sys.argv[1]](svc, build_baseline())
