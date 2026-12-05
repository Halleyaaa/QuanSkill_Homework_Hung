# K10 · Chapter 8 Findings Report — Embeddings & Semantic Search

**Student:** Nguyen Tien Viet Hung · K10 · **Track:** Customer Support Assistant · **Notebook:** `K10_Ch08_HW_Nguyen_Tien_Viet_Hung.ipynb`
(executed top to bottom in **Google Colab**, outputs saved) · Page references are printed pages (PDF = printed + 30).

> **Backend.** Dense retrieval uses the neural model `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions, L2-normalised),
> backend `NEURAL_SENTENCE_TRANSFORMER`, run on CPU in Colab. *Version note:* my first run in a local environment could not
> download the model (HTTP 403) and used the notebook's LSA fallback. That version is **superseded** by this Colab run, and no
> LSA number is used below. Corpus: the notebook's 20 synthetic sentences in 4 documents (teaching records, not real sources).

## 1 · Objective and definitions (Part A)

**Objective.** Build a source-aware retrieval index (sentences → chunks → vectors + metadata), compare it with a TF-IDF lexical
baseline on the same chunks and labels, and find where each one fails, as the retrieval half of the future RAG MVP (§8.38, pp. 888–908).
**Embedding:** a learned function that maps text to a fixed-length vector, so that texts with similar meaning lie close together
(§8.10, p. 841). **Cosine similarity:** the cosine of the angle between two vectors, $\frac{x\cdot y}{\|x\|\|y\|}$. It measures
*direction*, not length, and it is **not a probability** of relevance (§8.7, pp. 836–838). The full A1 definition table is in Appendix A.

**A2 (≈150 words).** "Why did the car stop?" and "The vehicle halted due to an obstruction" share **no content word**
(car/vehicle, stop/halted), so a term-overlap system gives this pair a score near zero. A trained sentence encoder has seen
*car* and *vehicle*, and *stop* and *halt*, in similar contexts during training, so it places both sentences close together in
vector space and retrieves the passage. My run shows this concretely: the paraphrase "Why do old sequence signals get weaker?"
scored **0.000** against every chunk with TF-IDF, while MiniLM ranked the correct RNN chunk first (**0.466**). **Lexical search is
preferable** when the query contains an exact identifier (`ERR_5027`, `HTTP 503`, an order or product ID). These tokens carry
meaning only as exact strings, and a dense model may treat `ERR_5027` and `ERR_5028` as nearly identical (pp. 828–832, 847–848).

**A3 — offline/online flow (pp. 850–853, 888–889):**

![](fig/flow.png){width=100%}

## 2 · Mathematics (Part B, verified in the notebook's STUDENT TASK 1 cell)

| # | Working | Result and meaning |
|---|---|---|
| B1 | $x\cdot y=1\cdot2+2\cdot0+3\cdot1=2+0+3$ | **5**: unnormalised alignment; grows with both direction *and* length |
| B2 | $\sqrt{3^2+4^2}=\sqrt{25}$; $\hat v=[3/5,4/5]$; $\sqrt{0.36+0.64}$ | $\|v\|=$ **5**, $\hat v=$ **[0.6, 0.8]**, $\|\hat v\|=$ **1** |
| B3 | $\cos=\frac{1}{1\cdot\sqrt2}$; $\|[1,0]-[1,1]\|=\|[0,-1]\|$ | cos **0.7071**, Euclidean **1.0**. Cosine ignores length; Euclidean is affected by both length and direction |
| B4 | $\|\hat x-\hat y\|^2=\hat x\cdot\hat x-2\hat x\cdot\hat y+\hat y\cdot\hat y=1-2\cos+1$ | $=$ **2 − 2cos**, so for unit vectors "max cosine" = "min distance" (code: 0.804771 = 0.804771) |
| B5 | $100{,}000\times384\times4$ bytes | **153,600,000 B = 153.6 MB** (146.5 MiB); excludes IDs, text, metadata, index/graph structures, DB overhead |
| B6 | stride $=L-O=500-100$ | **400** tokens; too much overlap means many duplicated chunks, a bigger index, the same fact filling top-k, and $O\ge L$ gives stride ≤ 0 (no progress) |
| B7 | P@5 $=3/5$; R@5 $=3/4$; Hit = (hits > 0) | **0.60, 0.75, 1** |
| B8 | MRR $=\frac{1+\frac12+\frac14+1+\frac15}{5}=\frac{2.95}{5}$; $0.79-0.68$; $0.11/0.68$ | MRR **0.59**; +**0.11** absolute (11 pp); **+16.2%** relative |

## 3 · Implementation (Part C)

**C1 chunking (20 sentences).** Default (20,35,1): **12 chunks**, mean 22.2 words, 8 sentences repeated (40% duplication). Task
settings (30,45,0): **7 chunks**, 0 repeats. (55,75,1): **4 chunks**, 0 repeats. No chunk exceeded its max, and every chunk keeps
`page_start/page_end`, `sentence_ids` and a SHA-256 of its text.
**C2 index.** E has shape **(12, 384)**, is finite and has unit norms (assertions pass); raw vectors 18,432 bytes. For "How is
attention scaling computed?" the top-3 are the three attention chunks (0.686, 0.660, 0.622), led by the best evidence
`doc_attention_c0002`, with a clear gap to rank 4 (0.309).
**C3 lexical vs dense** (5 query types):

| Type | Query | Dense top-1 (score) | TF-IDF top-1 (score) | Correct? |
|---|---|---|---|---|
| paraphrase | Why do old sequence signals get weaker? | rnn_c0001 (**0.466**) | attention_c0001 (0.000) | ✓ dense · ✗ TF-IDF (no shared word) |
| exact ID | ERR_5027 | operations_c0002 (0.589) | operations_c0002 (0.157) | ✓ both |
| irrelevant | What is the best recipe for pho? | rnn_c0002 (**0.054**) | operations_c0002 (0.168) | nothing should be returned |
| ambiguous | How are scores computed? | attention_c0001 (0.280) | attention_c0001 (0.241) | plausible, but retrieval doc also fits |
| long | (BPTT, earliest inputs…) | rnn_c0001 (0.698) | rnn_c0001 (0.383) | ✓ both; TF-IDF ranks 2–3 drift to operations chunks |

Two differences: (1) the **paraphrase** is solved only by MiniLM; (2) on the **long** query TF-IDF fills ranks 2–3 with operations
chunks while MiniLM stays on the RNN topic. Score scales are not comparable (0.589 vs 0.157 for the same chunk), and the
out-of-scope query now gets a low dense score but a *higher* TF-IDF score, because "what" matches an RNN sentence.
**C4.** Vectors, metadata, manifest (backend, model, dimension = 384, normalisation, processing version) and metrics were saved,
reloaded and verified. Cited result: **[doc_rnn, p.4, doc_rnn_c0001]** (score 0.7383).

## 4 · Evaluation and debugging (Part D)

**D1.** Labels were written per **sentence** before any metric was computed. A chunk counts as relevant if it contains a gold
sentence. q01–q08 are pre-registered. q09 (paraphrase) and q10 (`What does ERR_5027 mean?`) were added *after* C3 and are
reported separately as stress queries.

| Set | Retriever | P@5 | R@5 | Hit@5 | MRR | R@1 / R@3 |
|---|---|---|---|---|---|---|
| q01–q08 | Dense (MiniLM) | 0.375 | **1.000** | 1.000 | **1.000** | 0.604 / **1.000** |
| q01–q08 | TF-IDF | 0.375 | 1.000 | 1.000 | 1.000 | 0.604 / 0.938 |
| q01–q10 | Dense (MiniLM) | **0.380** | **1.000** | **1.000** | **1.000** | 0.583 / 1.000 |
| q01–q10 | TF-IDF | 0.340 | 0.900 | 0.900 | 0.833 | 0.483 / 0.800 |

| Query | First relevant rank (dense / TF-IDF) | Recall@5 | Winner | Why? |
|---|---|---|---|---|
| q01, q02, q04 | 1 / 1 | 1.0 / 1.0 | tie | shared words ("early", "square root", "checkout outage") |
| q08 | 1 / 1 | 1.0 / 1.0 | tie | but dense rank 3 is a false positive (see D3) |
| q09 | **1** / none | 1.0 / 0 | **dense** | paraphrase, zero word overlap |
| q10 | **1** / 3 | 1.0 / 1.0 | **dense** | TF-IDF lets "what" outweigh the code |

**Interpretation.** On the eight pre-registered queries the two methods are practically tied (dense only better at k = 3:
P@3 0.625 vs 0.583, R@3 1.000 vs 0.938), because those questions share vocabulary with their answers. All of the dense gain
on q01–q10 (MRR +0.167 absolute, +20% relative; R@5 +0.10) comes from **two queries chosen after I saw C3**. The honest claim
is therefore *"MiniLM fixes vocabulary mismatch; otherwise tie"*, not a general improvement.
**D2 ablations.** Chunking (k=3, q01–q08): (18,32,0) 9 chunks → P@3 0.333, MRR 0.938 / 0.917 (dense / TF-IDF); (20,35,1) 12 chunks
→ P@3 0.625 / 0.583, MRR 1.0; (35,60,1) 7 chunks → P@3 0.458, MRR 1.0. Without overlap the first relevant chunk sometimes drops
below rank 1. Top-k (q01–q10): dense recall reaches **1.000 already at k = 3** (TF-IDF 0.800), while precision falls to 0.38 at k = 5.
**k = 3** is my starting point for RAG.

![](fig/ch8_fig1.png){width=64%} ![](fig/ch8_fig2.png){width=35%}

**D3 three errors → layer → fix.** (1) q08 "very large values … before a softmax": dense rank 3 is `doc_rnn_c0002` about
*shrinking gradients* (0.415, close to the correct #2 at 0.506) (**representation/ranking**) → cross-encoder reranker or a
relative score-gap cut. (2) The out-of-scope "pho" query still returns top-5, even though its best score is only 0.054
(**decision layer**) → minimum-score gate tuned on a set of out-of-scope queries (in-domain top-1 scores here are ≥ 0.28), return
"no evidence". (3) Ambiguous "How are scores computed?": only the attention reading appears (0.280); cosine scoring in
`doc_retrieval_c0002` is not in the top-3 (**query understanding**) → diversify across documents (MMR) or ask a clarifying question.
**Cost:** dense query 17.9 ms mean vs TF-IDF 0.62 ms (≈ 29×) on Colab CPU; TF-IDF stays useful for exact IDs (`HTTP 503`: 0.414 at rank 1).

## 5 · Limitations and next steps toward RAG

Synthetic 20-sentence corpus; 10 queries with single-annotator labels, two of them added after inspection; word counts used as a
proxy for tokens; exact NumPy search only (FAISS not installed). **Next:** (1) add more paraphrase and out-of-scope queries
*before* looking at results, and tune the abstention threshold on them; (2) hybrid routing: exact match first when an ID pattern
is present; (3) apply the pipeline to my Week 2 ShopNova knowledge base (47 sentence records from the Ch7 midterm notebook);
(4) Week 8: pass the top-3 cited chunks into the Week 7 structured generator, with a `citations` field validated against the
retrieved IDs.

---

## Appendix A — A1 definitions (my own words, with an example)

| Term | Definition | Example from this lab |
|---|---|---|
| Lexical search | ranks text by shared terms (TF-IDF, BM25) | `ERR_5027` found by exact token match |
| Semantic search | ranks text by closeness of learned meaning vectors | MiniLM matched "signals get weaker" to vanishing gradients |
| Embedding | learned map from text to a d-dimensional vector | MiniLM: d = 384 |
| Sparse representation | most coordinates are 0; one per vocabulary term | TF-IDF row for a chunk |
| Dense representation | every coordinate is used; compact, distributed | 384-dim MiniLM vector |
| Cosine similarity | cosine of the angle between two vectors; direction only | 0.7071 for [1,0],[1,1] |
| L2 norm / normalisation | vector length / dividing by it to get length 1 | [3,4] → [0.6,0.8] |
| Distributional idea | words in similar contexts get similar meanings | car/vehicle both near "drive" |
| CBOW / Skip-Gram | predict the centre word from its context / context from the centre word | pairs table in the lab |
| Contextual embedding | a token's vector depends on its sentence | "bank" (loan) ≠ "bank" (river) |
| Bi-encoder | query and passages are encoded separately, then compared | pre-computed E, then `E @ q` |
| Chunk / overlap | searchable evidence unit / sentences repeated across a boundary | 12 chunks, 8 repeated sentences |
| ANN / vector index | approximate nearest-neighbour search / stored searchable vector structure | not needed at 12 vectors (exact) |
| Recall@k / MRR | share of known evidence in top-k / mean of 1 ÷ (first relevant rank) | dense 1.000 / 1.000 on q01–q10 |

**Reflection.** *Main takeaway:* a learned encoder fixes vocabulary mismatch, but similarity is still not relevance: the
retriever returned top-5 for a pho recipe. *Most surprising result:* the gain was zero on my eight pre-registered queries and
appeared only on the two hard ones. *Before real business use:* more pre-registered hard queries, an abstention threshold, a
reranker, and labels from two annotators on real support questions.
