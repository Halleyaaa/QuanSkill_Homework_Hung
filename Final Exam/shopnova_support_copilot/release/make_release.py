"""Release record:  python release/make_release.py write | verify
The manifest ties code, data, settings, cases and results together. `verify` lists every file that no longer matches."""
import hashlib
import json
import platform
import sys
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = sorted([str(p.relative_to(ROOT).as_posix()) for p in (ROOT / "src").rglob("*.py")]) + [
    "app.py", "healthcheck.py", "monitor.py", "requirements.txt", "configs/app_config.json", "data/knowledge_articles_w2.jsonl",
    "data/build_policies.py", "data/build_policies_vi.py", "data/policies_vi.json", "data/knowledge_articles.jsonl", "docs/RELEASE_RULE.md",
    "db/schema_sqlserver.sql", "db/setup_db.py", "data/golden_chat.json", "eval/run_golden_chat.py", "eval/cases_dev.csv",
    "eval/cases_test.csv", "eval/cases_vi_dev.csv", "eval/cases_vi_test.csv", "eval/run_vi_eval.py",
    "eval/results_final/vi_results.csv", "eval/results_final/vi_test_results.json", "eval/run_final_eval.py", "eval/run_retrieval_eval.py",
    "eval/results_final/retrieval_results.json", "eval/results_final/results.csv", "eval/results_final/test_results.json"]


def sha(p):
    return hashlib.sha256((ROOT / p).read_bytes()).hexdigest()


def write():
    cfg = json.loads((ROOT / "configs/app_config.json").read_text(encoding="utf-8"))
    res = json.loads((ROOT / "eval/results_final/test_results.json").read_text(encoding="utf-8"))
    c, b = res["candidate"], res["baseline"]
    vi = json.loads((ROOT / "eval/results_final/vi_test_results.json").read_text(encoding="utf-8"))["candidate"]
    manifest = {"version": f"v{cfg['app_version']}", "candidate_hash": res["candidate_hash"], "decision": res["decision"],
                "python": platform.python_version(),
                "packages": {k: version(k) for k in ("streamlit", "scikit-learn", "numpy", "pyodbc")},
                "files": {f: sha(f) for f in FILES}}
    (ROOT / "release/release_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    text = f"""Version: v{cfg['app_version']} (candidate hash {res['candidate_hash']})
Route: local application, simulated deployment, no cloud
Code: app.py, src/copilot/, db/, eval/run_final_eval.py
Data: data/knowledge_articles.jsonl (20 fictional policies, policy set final-v1.0), copied to the database by db/setup_db.py
Method: TF-IDF (word 1-2 grams, mean of paragraph and best-sentence cosine) + rule checks on policy conditions; no LLM, no random seed
Settings: abstention threshold {cfg['abstain_threshold']}, up to {cfg['max_chunks']} passages, up to {cfg['max_sentences_per_chunk']} sentences each
Evaluation: eval/cases_test.csv (30 held-out cases, 12 difficult), eval/results_final/results.csv
Baseline: {b['all']['passed']}/{b['all']['n']} passed, {b['unsafe_drafts']} unsafe drafts
Candidate: {c['all']['passed']}/{c['all']['n']} passed, {c['difficult']['passed']}/{c['difficult']['n']} difficult, {c['unsafe_drafts']} unsafe drafts
Vietnamese (24 other cases): {vi['all']['passed']}/{vi['all']['n']} passed, {vi['unsafe_drafts']} unsafe drafts
Search and citations, separately: eval/results_final/retrieval_results.json
Recovery check: release/recovery_log.md
Previous version kept: W9_W10/shopnova_support_copilot
Decision: {res['decision']}
"""
    (ROOT / "release/release.txt").write_text(text, encoding="utf-8", newline="\n")
    print(text)


def verify():
    m = json.loads((ROOT / "release/release_manifest.json").read_text(encoding="utf-8"))
    changed = [f for f, h in m["files"].items() if not (ROOT / f).is_file() or sha(f) != h]
    print("MATCH: all files are the released ones" if not changed else "CHANGED: " + ", ".join(changed))
    return 1 if changed else 0


if __name__ == "__main__":
    if sys.argv[1:] not in (["write"], ["verify"]):
        raise SystemExit("Usage: python release/make_release.py write|verify")
    raise SystemExit(write() if sys.argv[1] == "write" else verify())
