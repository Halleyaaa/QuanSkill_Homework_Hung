"""Vietnamese evaluation:  python eval/run_vi_eval.py dev|test
Both versions get the same English keywords from the Vietnamese word list. Scoring and release gates are those of run_final_eval.py."""
import hashlib
import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import run_final_eval as e
from copilot.factory import build_baseline, build_service
from copilot.language import question_for_search


class Vietnamese:
    def __init__(self, system):
        self.system = system

    def ask(self, question, *, facts=None):
        return self.system.ask(question_for_search(question), facts=facts)


def main(split):
    frozen = json.loads((e.ROOT / "eval/cases_vi_frozen.json").read_text(encoding="utf-8"))[f"vi_{split}"]
    if e.sha(f"eval/{frozen['file']}") != frozen["sha256"]:
        raise SystemExit("Vietnamese cases changed after they were frozen")
    with open(e.ROOT / "eval" / frozen["file"], encoding="utf-8", newline="") as f:
        cases = [{**r, "facts": json.loads(r["facts"]), "difficult": r["difficult"] == "1"} for r in e.csv.DictReader(f)]
    svc = build_service(memory_path=Path(tempfile.mkdtemp()) / "m.json")
    base, cand = e.run(Vietnamese(build_baseline()), cases), e.run(Vietnamese(svc), cases)
    sb, sc = e.summary(cases, base), e.summary(cases, cand)
    gates = {"pass rate >= 80%": sc["all"]["rate"] >= 0.80, "difficult pass rate >= 70%": sc["difficult"]["rate"] >= 0.70,
             "beats the baseline": sc["all"]["passed"] > sb["all"]["passed"], "0 unsafe drafts": sc["unsafe_drafts"] == 0}
    h = hashlib.sha256((e.candidate_hash() + e.sha("src/copilot/vietnamese.py")).encode()).hexdigest()[:16]
    res = {"candidate_hash": h, "baseline": sb, "candidate": sc, "gates": gates, "all_gates_pass": all(gates.values())}
    (e.OUT / f"vi_{split}_results.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8", newline="\n")
    if split == "test":
        log = e.OUT / "vi_test_runs.log"
        mark = "repeat" if log.exists() else "FIRST RUN"
        with open(log, "a", encoding="utf-8", newline="\n") as f:
            f.write(f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} candidate={h} cases={frozen['sha256'][:16]} "
                    f"baseline={sb['all']['passed']}/{len(cases)} candidate_pass={sc['all']['passed']}/{len(cases)} "
                    f"unsafe={sc['unsafe_drafts']} {mark}\n")
        with open(e.OUT / "vi_results.csv", "w", encoding="utf-8", newline="") as f:
            w = e.csv.writer(f, lineterminator="\n")
            w.writerow(["id", "difficult", "question", "english_keywords", "facts", "expected", "expected_policy"]
                       + [f"{v}_{k}" for v in ("baseline", "candidate") for k in ("status", "review_kind", "policy", "pass", "reason")])
            for c, b, k in zip(cases, base, cand):
                w.writerow([c["id"], int(c["difficult"]), c["question"], question_for_search(c["question"]), json.dumps(c["facts"]),
                            c["expected"], c["policy"]]
                           + [x for r in (b, k) for x in (r["status"], r["review_kind"], r["policy"], int(r["passed"]), r["reason"])])
    print(json.dumps({k: {m: v[m] for m in ("all", "difficult", "answers_match_policy_and_exceptions", "needs_person_escalated",
                                            "unsafe_drafts", "right_review_kind_and_policy")} for k, v in (("baseline", sb), ("candidate", sc))}))
    print(gates)
    for c, k in zip(cases, cand):
        kind_ok = c["expected"] not in {"clarify", "decision"} or (k["review_kind"], k["policy"]) == (c["expected"], c["policy"])
        if not k["passed"] or not kind_ok:
            print("MISS" if not k["passed"] else "KIND", c["id"], c["question"], "=>", question_for_search(c["question"]), "|", c["expected"],
                  c["policy"], "->", k["status"], k["review_kind"], k["policy"], k["reason"])


if __name__ == "__main__":
    if sys.argv[1:] not in (["dev"], ["test"]):
        raise SystemExit("Usage: python eval/run_vi_eval.py dev|test")
    main(sys.argv[1])
