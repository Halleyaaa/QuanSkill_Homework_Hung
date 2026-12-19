"""Evaluation for the ShopNova Support Copilot (synthetic, small; not benchmark evidence).

1. Abstention threshold: sweep tau on DEV only, pick the best (ties -> higher tau = safer), run TEST once.
2. Continuity (Ch12 ablation): follow-ups with vs without conversation history.
3. Personalisation + isolation: owner vs other agent, memory on vs off.
4. Service latency (CPU, after validation; not browser latency).
"""
import json
import statistics
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from copilot.factory import build_service, load_config  # noqa: E402
from copilot.memory import save_explicit_memory, write_policy  # noqa: E402
from copilot.schemas import ConversationTurn  # noqa: E402

Q = json.loads((ROOT / "eval/questions.json").read_text())
OUT = ROOT / "eval/results"
OUT.mkdir(parents=True, exist_ok=True)
svc = build_service(memory_path=Path(tempfile.mkdtemp()) / "m.json")
backend = svc.rag_service


def judge(split, tau):
    backend.abstain_threshold = tau
    rows = []
    for q, gold in split["in_scope"]:
        r = svc.ask(q)
        top = r.sources[0].label.split(" · ")[0] if r.sources else None
        rows.append({"q": q, "kind": "in", "gold": gold, "status": r.status, "top_article": top,
                     "ok": r.status == "answer" and top == gold,
                     "wrong_answer": r.status == "answer" and top != gold})
    for q in split["out_of_scope"]:
        r = svc.ask(q)
        rows.append({"q": q, "kind": "out", "status": r.status, "ok": r.status == "abstain",
                     "wrong_answer": r.status == "answer"})
    n_in = len(split["in_scope"]); n_out = len(split["out_of_scope"])
    m = {"tau": tau,
         "accuracy": sum(x["ok"] for x in rows) / len(rows),
         "in_scope_correct_answer_rate": sum(x["ok"] for x in rows if x["kind"] == "in") / n_in,
         "in_scope_abstain_rate": sum(x["status"] == "abstain" for x in rows if x["kind"] == "in") / n_in,
         "in_scope_wrong_article_rate": sum(x["wrong_answer"] for x in rows if x["kind"] == "in") / n_in,
         "out_of_scope_abstain_rate": sum(x["ok"] for x in rows if x["kind"] == "out") / n_out,
         "n": len(rows)}
    return m, rows


# 1. threshold sweep on DEV
taus = [round(0.05 + 0.01 * i, 2) for i in range(31)]
sweep = [judge(Q["dev"], t)[0] for t in taus]
best = max(sweep, key=lambda m: (m["accuracy"], m["tau"]))
cfg_tau = load_config()["abstain_threshold"]
dev_at_cfg, _ = judge(Q["dev"], cfg_tau)
test_m, test_rows = judge(Q["test"], cfg_tau)        # run ONCE with the configured threshold

# 2. continuity ablation (stateless vs history; contextualizer v1 vs v2; diagnosed set vs holdout)
def continuity(cases, use_history, mode):
    svc.contextualizer_mode = mode
    out = []
    for first, follow, gold, snippet in cases:
        r1 = svc.ask(first)
        first_top = r1.sources[0].label.split(" · ")[0] if r1.sources else None
        hist = [ConversationTurn("user", first),
                ConversationTurn("assistant", r1.answer or r1.message, topic_ids=r1.trace.get("topic_ids", []))]
        r2 = svc.ask(follow, history=hist if use_history else [])
        top = r2.sources[0].label.split(" · ")[0] if r2.sources else None
        out.append({"first": first, "first_turn_article": first_top, "first_turn_ok": first_top == gold,
                    "followup": follow, "status": r2.status, "top_article": top,
                    "retrieval_question": r2.trace.get("retrieval_question"),
                    "ok": r2.status == "answer" and top == gold and snippet.lower() in r2.answer.lower()})
    return {"continuity": sum(x["ok"] for x in out) / len(out),
            "first_turn_correct": sum(x["first_turn_ok"] for x in out) / len(out), "cases": out}

cont = {}
for set_name in ["followups", "followups_holdout"]:
    cont[set_name] = {"stateless": continuity(Q[set_name], False, "title"),
                      "history_v1_title": continuity(Q[set_name], True, "title"),
                      "history_v2_question_title": continuity(Q[set_name], True, "question+title")}
svc.contextualizer_mode = "title"   # v1 kept as default: v2 did not help on the holdout

# 3. personalisation + isolation
store = svc.memory_store
pref = save_explicit_memory(store, write_policy("Answer in bullet points", "preference", explicit=True),
                            "agent", "agent_hung", importance=0.9)
probe = [q for q, _ in Q["test"]["in_scope"]]
pers = {}
for label, agent, mem in [("owner_memory_on", "agent_hung", True), ("owner_memory_off", "agent_hung", False),
                          ("other_agent_memory_on", "agent_mai", True)]:
    answered = [svc.ask(q, agent_id=agent, memory_enabled=mem) for q in probe]
    answered = [r for r in answered if r.status == "answer"]
    pers[label] = {"bullet_format_rate": sum(r.answer.startswith("- ") for r in answered) / len(answered),
                   "pref_in_candidates": sum(pref.memory_id in r.trace.get("memory_candidate_ids", []) for r in answered),
                   "answered": len(answered)}

# 4. latency
lat = [svc.ask(q).latency_seconds for q, _ in Q["dev"]["in_scope"] * 5]
latency = {"mean_ms": round(1000 * statistics.mean(lat), 3), "p95_ms": round(1000 * sorted(lat)[int(0.95 * len(lat)) - 1], 3),
           "n": len(lat), "note": "service time after validation on 2-core CPU; excludes Streamlit rendering"}

results = {"synthetic": True, "abstain_threshold_config": cfg_tau, "dev_best_tau": best["tau"],
           "dev_at_config": dev_at_cfg, "test_at_config": test_m, "test_rows": test_rows,
           "continuity": cont, "personalisation": pers, "latency": latency, "dev_sweep": sweep}
(OUT / "eval_results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False))

# charts
fig, ax = plt.subplots(figsize=(6.4, 3.2), dpi=180)
ax.plot(taus, [m["in_scope_correct_answer_rate"] for m in sweep], "o-", ms=3, color="#1F2A44", label="in-scope answered correctly")
ax.plot(taus, [m["out_of_scope_abstain_rate"] for m in sweep], "s-", ms=3, color="#E07A00", label="out-of-scope abstained")
ax.axvline(cfg_tau, ls="--", color="#0F766E"); ax.text(cfg_tau + .004, .05, f"τ = {cfg_tau}", color="#0F766E", fontsize=8)
ax.set_xlabel("abstention threshold τ (TF-IDF cosine)"); ax.set_ylim(0, 1.05); ax.grid(alpha=.3); ax.legend(fontsize=7, loc="lower left")
ax.set_title("DEV sweep (12 in-scope + 6 out-of-scope questions)", fontsize=9); fig.tight_layout(); fig.savefig(OUT / "threshold_sweep.png")

fig, ax = plt.subplots(figsize=(6.4, 3.0), dpi=180)
import numpy as np
conds = [("stateless", "stateless", "#E07A00"), ("history_v1_title", "history, v1 (title)", "#8A94A6"),
         ("history_v2_question_title", "history, v2 (question+title)", "#1F2A44")]
sets = [("followups", "diagnosed set (8)"), ("followups_holdout", "holdout (4)")]
x = np.arange(len(sets))
for k, (key, lab, col) in enumerate(conds):
    v = [cont[s][key]["continuity"] for s, _ in sets]
    ax.bar(x + (k - 1) * .25, v, .25, color=col, label=lab)
    for xi, vi in zip(x + (k - 1) * .25, v): ax.text(xi, vi + .03, f"{vi:.2f}", ha="center", fontsize=7)
ax.set_xticks(x, [l for _, l in sets], fontsize=8); ax.set_ylim(0, 1.3); ax.set_ylabel("follow-up continuity", fontsize=8)
ax.legend(fontsize=7, loc="upper left"); ax.grid(axis="y", alpha=.3)
ax.set_title("Ch12 ablation: conversation history for follow-ups (synthetic)", fontsize=9); fig.tight_layout(); fig.savefig(OUT / "continuity_ablation.png")

print(json.dumps({k: results[k] for k in ["abstain_threshold_config", "dev_best_tau", "dev_at_config", "test_at_config", "latency"]}, indent=1))
print({s: {k: (v["continuity"], v["first_turn_correct"]) for k, v in c.items()} for s, c in cont.items()}); print(pers)
for r in test_rows:
    if not r["ok"]: print("TEST MISS:", r)
for sname, c in cont.items():
    for c2 in c["history_v2_question_title"]["cases"]:
        if not c2["ok"]: print("CONT MISS v2", sname, c2)
