"""Search and citations, measured separately from the pass rate:  python eval/run_retrieval_eval.py

Search: is the expected policy ranked first (or in the first three)? Raw ranking only: no threshold, no rules.
Citations: is every sentence of a draft really in the paragraph it cites, and is that the expected policy?
Same frozen test cases as the main evaluation. This analysis was added after the test and changed nothing in the system.
"""
import csv
import json
import re
import tempfile
from pathlib import Path

import run_final_eval as e
from copilot.factory import build_baseline, build_service
from copilot.language import question_for_search


def vi_cases():
    frozen = json.loads((e.ROOT / "eval/cases_vi_frozen.json").read_text(encoding="utf-8"))["vi_test"]
    if e.sha(f"eval/{frozen['file']}") != frozen["sha256"]:
        raise SystemExit("Vietnamese cases changed after they were frozen")
    with open(e.ROOT / "eval" / frozen["file"], encoding="utf-8", newline="") as f:
        return [{**r, "question": question_for_search(r["question"]), "facts": json.loads(r["facts"])} for r in csv.DictReader(f)]


def measure(cases, svc, baseline):
    backend = svc.rag_service
    paragraph = {(c["article_id"], str(c["paragraph"])): c["text"] for c in backend.chunks}
    known = [c for c in cases if c["policy"]]
    top1 = top3 = base1 = 0
    missed = []
    for c in known:
        ranked = list(dict.fromkeys(ch["article_id"] for _, ch in backend.score(c["question"])))
        top1 += ranked[0] == c["policy"]
        top3 += c["policy"] in ranked[:3]
        b = baseline.ask(c["question"], facts=c["facts"])
        base1 += bool(b.sources) and b.sources[0].label.startswith(c["policy"] + " ")
        if ranked[0] != c["policy"]:
            missed.append(f"{c['id']} expected {c['policy']}, ranked first {ranked[0]}")
    sentences = supported = drafts = right = 0
    for c in cases:
        r = svc.ask(c["question"], facts=c["facts"])
        if r.status != "answer":
            continue
        drafts += 1
        labels = {s.citation: s.label.split(" · ") for s in r.sources}
        right += labels["S1"][0] == c["policy"]
        for text, cit in re.findall(r"(.+?) \[(S\d+)\]\s*", r.answer):
            sentences += 1
            pid, para = labels[cit][0], labels[cit][2].lstrip("¶")
            supported += text.strip() in paragraph[(pid, para)]
    return {"search": {"cases_with_a_policy": len(known), "candidate_first": top1, "candidate_in_first_3": top3, "baseline_first": base1,
                       "not_first": missed},
            "citations": {"drafts": drafts, "first_citation_is_expected_policy": right, "sentences": sentences,
                          "sentences_found_in_cited_paragraph": supported}}


if __name__ == "__main__":
    svc, base = build_service(memory_path=Path(tempfile.mkdtemp()) / "m.json"), build_baseline()
    res = {"candidate_hash": e.candidate_hash(), "english": measure(e.load_cases("test"), svc, base), "vietnamese": measure(vi_cases(), svc, base)}
    (e.OUT / "retrieval_results.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(res, indent=1))
