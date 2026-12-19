# ShopNova Support Copilot — K10 Chapters 11 + 12 project

**Student:** Nguyen Tien Viet Hung · K10 · **Track:** Customer Support Assistant (fictional retailer ShopNova, synthetic data)

A small Streamlit application that helps a Tier-1 support agent answer policy questions from the **approved ShopNova
knowledge base** produced by my Week 2 pipeline, and that remembers what matters, under control:

- **Chapter 11 (Week 9), notebook → AI application:** thin page → application service → backend, with four product outcomes
  (answer / abstain / invalid / error), readable sources, request IDs, a startup guard, a resource cache keyed on the
  artifact version, separate session state per agent and ticket, and deterministic tests.
- **Chapter 12 (Week 10), memory, state and personalisation:** bounded conversation history, follow-up rewriting
  (the original question is kept), scoped persistent memory (agent / ticket), an explicit and conservative write policy,
  expiry, relevance + recency + importance scoring, a memory inspector with delete, isolation tests and an ablation.

> **Honesty notes.** All data is synthetic. There is **no LLM**: answers are *extractive* (approved KB sentences with
> citations), and retrieval is TF-IDF, because a neural encoder could not be downloaded in my build environment.
> The backend keeps the Chapter 11 request/result boundary, so my Week 6 MiniLM retriever or a real generator can replace
> it without changing the UI. The memory store is a single-user JSON file for teaching, not a production database.
> Login is simulated: the agent and ticket come from the sidebar configuration, never from chat text.

## Demo

`../K10_Ch11_Ch12_Demo_Nguyen_Tien_Viet_Hung.mp4` (2 min 22 s, one folder up) shows the real app, driven by a script with captions:

| # | What you see | Chapter idea |
|---|---|---|
| 1 | Grounded answer + source (KB-002 · ¶1 · v2.4) | Ch11 *answer*, readable provenance |
| 2 | "What about e-wallet?" rewritten with the previous topic | Ch12 contextualisation |
| 3 | Weather question → abstain | Ch11 *abstain*, threshold τ = 0.20 |
| 4 | Card number in the question → rejected before the backend | Ch11 *invalid* (KB-006/007 policy) |
| 5 | `simulate failure` → safe message + request ID | Ch11 *error* |
| 6 | Agent saves "Answer in bullet points" → format changes | Ch12 explicit write, personalisation |
| 7 | Ticket memory "customer already tried the reset link" → shown as a note | Ch12 Track C: attempted troubleshooting |
| 8 | Memory text with a card number → not saved | Ch12 write policy |
| 9 | Another agent → no bullets, preference not visible | Ch12 isolation |
| 10 | Clear conversation → memory still in the inspector | session state ≠ persistent memory |

Screenshots are in `docs/screenshots/`. The full write-up is `../K10_Ch11_Ch12_Project_Report_Nguyen_Tien_Viet_Hung.pdf` (source: `docs/report.md`).

## Run it

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py          # opens http://localhost:8501
python -m pytest -q tests               # 22 tests
python eval/run_eval.py                 # writes eval/results/
```

Try: *How long does a card refund take?* → *What about e-wallet?*; *What is the weather in Hanoi today?*; `simulate failure`;
then save a preference or a ticket memory in **Save to memory** and ask again. To test the startup guard, rename
`data/knowledge_articles.jsonl` and reload.

## Structure

```
app.py                         thin Streamlit page (render + collect input only)
configs/app_config.json        KB path, memory path, abstention threshold, demo agents/tickets
data/knowledge_articles.jsonl  copy of W2 data/processed/knowledge (9 approved articles)
src/copilot/schemas.py         request/result, product response, conversation turn, memory record
src/copilot/kb_backend.py      TF-IDF retrieval over approved paragraphs, extractive cited answer, abstention
src/copilot/service.py         validate → contextualise → read memory → call → map (4 outcomes) + trace
src/copilot/conversation.py    bounded history, follow-up rewrite (v1 title / v2 question+title), summary
src/copilot/memory.py          JSON store (atomic writes), write policy, scoped retriever, budget
src/copilot/factory.py         builds the service; artifact_version() is the cache key
tests/                         22 deterministic tests (Ch11 + Ch12 acceptance)
eval/                          questions (dev/test/follow-ups), run_eval.py, results + charts
docs/                          report, architecture diagram, screenshots
demo/record_demo.py            Playwright script that recorded the demo (video is one folder up)
```

## Key results (synthetic, small; not benchmark evidence)

- Abstention threshold τ = 0.20, inside the best plateau of the dev sweep (0.18–0.21).
- Held-out test (12 in-scope + 6 out-of-scope, run once): 9/12 answered from the correct article, 3/12 abstained,
  **0 wrong-article answers**, 6/6 out-of-scope abstained.
- Follow-up continuity: stateless 0/8 → with history 5/8 (diagnosed set) and 4/4 (holdout).
  A "smarter" rewrite (v2) did **not** help (5/8 and 3/4), so v1 stays the default.
- Personalisation: bullet format 9/9 for the owner with memory on, 0/9 with memory off, 0/9 for another agent;
  the owner's preference never appeared in the other agent's memory candidates.
- Service latency 0.39 ms mean (after validation, CPU, excludes Streamlit rendering).
