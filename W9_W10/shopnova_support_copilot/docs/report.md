# K10 · Chapters 11 + 12 Project — ShopNova Support Copilot

**Student:** Nguyen Tien Viet Hung · K10 · **Track:** Customer Support Assistant · **Demo:** `W9_W10/K10_Ch11_Ch12_Demo_Nguyen_Tien_Viet_Hung.mp4` (2:22)
· **Code:** `W9_W10/shopnova_support_copilot/` · Book: QuanSkill Ch. 11 (printed pp. 1346–1477) and Ch. 12 (pp. 1478–1650).

> **Disclosure.** Synthetic data only (my W2 ShopNova knowledge base). **No LLM**: answers are extractive, i.e. approved KB
> sentences with citations. Retrieval is TF-IDF, because a neural encoder could not be downloaded in my build environment. Login is
> simulated, and the memory store is a single-user JSON file. Every number below comes from `eval/run_eval.py` and is small-sample evidence,
> not a benchmark.

## 1 · Problem and what I built

A Tier-1 agent should not have to read Python objects or search several sources by hand (W1 problem). Chapter 11 asks for a usable
product around the RAG core. Chapter 12 adds controlled memory: follow-ups such as *"What about e-wallet?"* must work, and the agent's
preferences and the ticket's history must be remembered **without becoming evidence**. My project does both on top of the 9 approved
articles (20 paragraphs) from my W2 pipeline.

![Architecture: each block is a responsibility; the UI never calls the backend directly.](arch.png){width=100%}

| Book idea | Where it is implemented |
|---|---|
| Thin page, form, spinner, session state (§§11.13–11.21, 11.58–11.62) | `app.py`: one conversation per (agent, ticket) in `st.session_state` |
| Product schemas and four outcomes (§§11.53, 11.61) | `schemas.py` `AppResponse` (answer / abstain / invalid / error); `service.py` |
| Validate → call → map; safe errors with request ID (§§11.54, 11.67, 11.76) | invalid input never reaches the backend; card numbers and OTPs are rejected (KB-006/007 policy) |
| Factory + `st.cache_resource` keyed on artifact version (§§11.55–11.56) | `factory.artifact_version()` = hash of KB file + config |
| Bounded history, follow-up rewrite, original kept (§§12.39–12.46) | `conversation.py`; the rewritten query is shown under the answer and in the trace |
| Typed memory record, conservative explicit writes (§§12.51, 12.56) | `memory.py`: Save button only; card, email, phone and OTP text is refused; claims are stored as "Customer claims: …" |
| Scope before similarity; relevance + recency + importance (§§12.57–12.64) | scopes `agent` and `ticket`; expired or inactive records are dropped before scoring; S = .6R + .2C + .2I |
| Evidence authority, inspection, delete, clear ≠ delete (§§12.65–12.78) | memory changes *format* and adds labelled *notes*; inspector with delete; clearing the chat keeps memory |
| Tests, isolation, ablation (§§11.72–11.75, 12.86–12.88) | 22 pytest tests; owner/other-agent controls; history and memory on/off ablations |

## 2 · Evaluation (synthetic questions written before metrics were computed)

**Abstention threshold (W6 follow-up).** My W6 retriever returned top-k even for a pho recipe. Here, τ is chosen on a **dev** set
(12 in-scope + 6 out-of-scope questions). Dev accuracy is highest (0.889) on the plateau τ = 0.18–0.21, and I use τ = 0.20.
At that value dev gives 10/12 correct answers, 2/12 abstentions on in-scope questions, 6/6 out-of-scope abstained and 0 wrong-article
answers. The **test** set (12 + 6, new phrasings) was run once:

| Held-out test, τ = 0.20 | Result |
|---|---|
| In-scope answered from the correct article | **9/12 (75%)** |
| In-scope abstained (safe miss) | 3/12: "parcel arrived broken", "order placed at 6 pm", "money taken twice" |
| In-scope answered from a wrong article | **0/12** |
| Out-of-scope abstained | **6/6** |

All three misses are vocabulary mismatches (*broken* vs *damaged*, *6 pm* vs *15:00*, *money taken twice* vs *double charge*). This is
the same failure TF-IDF showed in W6, where MiniLM fixed the paraphrase. The system fails **safely**: it abstains instead of answering
from the wrong policy.

![Left: dev sweep of τ. Right: follow-up continuity ablation.](../eval/results/threshold_sweep.png){width=49%} ![](../eval/results/continuity_ablation.png){width=49%}

**Continuity (Ch12 ablation).** Without history, 0/8 follow-ups are answered correctly. With history (v1 rewrite = follow-up + title of
the previous answer's article) it is **5/8**. On 4 holdout cases written afterwards it is **4/4**. I then tried a "smarter" v2 that also
carries the previous question. It scored 5/8 and **3/4**, so it did **not** help and I kept v1. Debugging the earliest wrong stage
(§12.89) showed that 2 of the 3 v1 misses start in the *first* turn: one was abstained and one was retrieved from "Shipping fees"
instead of "Delivery times". The rewrite was not the cause.

**Personalisation and isolation.** With the preference "Answer in bullet points" saved for agent Hung, the format was applied to 9/9
answered test questions, to 0/9 with memory off, and to 0/9 for agent Mai. The preference never appeared in Mai's memory
candidates (negative control), and the cited sources were identical with and without memory, so evidence authority is preserved.
A ticket memory ("customer already tried the reset link") appears only as a labelled note on TCK-1042, never in the answer text and
not on other tickets.

**Latency.** Service time after validation was 0.39 ms mean and 0.48 ms p95 on 60 calls (2-core CPU, excluding Streamlit rendering).
A cold build including imports took ≈ 1.2 s and a warm request ≈ 1.4 ms, which is why the service is cached (§11.69).

## 3 · Failures I hit while building, and limitations

1. **Expander closed after a click** while recording the demo: Streamlit reran the page and the Trace expander collapsed. The fix
   was in the product: the rewritten query is now shown directly under the answer, which is also clearer for the agent.
2. **Test-parsing bug**: my first "every sentence comes from the KB" test split citations wrongly. I fixed the test, not the app.
3. **Limitations:** lexical retrieval (paraphrases abstain); crude plural stemming; extractive answers cannot combine facts
   across articles; JSON store is single-writer; simulated login; small single-annotator question sets.

## 4 · Business value (Ch11 §11.85, hypothetical) and next steps

Using H = N·Q·Δt/60 × adoption with assumed values of 10 agents × 90 policy questions per month × 4 min saved gives **60 h/month
potential**. At 70% adoption that is **42 h/month**. These numbers are not measured. Next steps: (1) plug the W6 MiniLM retriever behind the same
`RAGRequest` boundary and re-run the held-out test, starting with the 3 paraphrase misses; (2) a validated generator with a
`citations` field checked against retrieved IDs; (3) real authentication for agent and ticket scopes, and a database store;
(4) observe an untrained classmate completing a ticket (task completion, recoverability), as §11.79 suggests.

## Appendix · Screenshots from the demo video

![1 · answer with source](screenshots/01_answer_sources.jpg){width=49%} ![2 · follow-up rewritten](screenshots/02_followup_rewritten.jpg){width=49%}
![4 · invalid: card number](screenshots/04_invalid_card.jpg){width=49%} ![7 · ticket memory note](screenshots/06_ticket_memory_note.jpg){width=49%}
![8 · write policy blocks card number](screenshots/07_write_policy_blocked.jpg){width=49%} ![9 · other agent: no preference](screenshots/08_isolation_other_agent.jpg){width=49%}
