# W6 · Chapter 8 — Embeddings & Semantic Search

**Student:** Nguyen Tien Viet Hung · K10 · Track: Customer Support Assistant

| File | What it is |
|---|---|
| `K10_Ch08_HW_Nguyen_Tien_Viet_Hung.ipynb` | Lab notebook executed top to bottom in **Google Colab** with outputs saved; my answers are marked **Answer (Hung)** |
| `K10_Ch08_Findings_Report_Nguyen_Tien_Viet_Hung.pdf` / `.md` | Findings report (Parts A–D + definitions appendix) |
| `week06_index/` | Index manifest and evaluation metrics from the Colab run (see its README) |
| `fig/` | Offline/online flow diagram, chunking ablation and top-k charts |

## Backend
`sentence-transformers/all-MiniLM-L6-v2` (384 dims, normalised), backend `NEURAL_SENTENCE_TRANSFORMER`, CPU in Colab.
An earlier local run used the LSA fallback because HuggingFace was blocked (HTTP 403); it is superseded and not reported.

## Key results (corpus = notebook's 20 synthetic sentences, 12 chunks)
- q01–q08 (pre-registered): dense = TF-IDF at k=5 (P 0.375, R 1.000, MRR 1.000); dense better at k=3 (R 1.000 vs 0.938)
- q01–q10 (+2 stress queries): dense P@5 0.380, R@5 1.000, MRR 1.000 vs TF-IDF 0.340 / 0.900 / 0.833
- The gain comes only from the paraphrase (q09) and `What does ERR_5027 mean?` (q10)
- Remaining failures: q08 false positive at rank 3; out-of-scope query still returns top-k (best score 0.054); ambiguous query shows one reading only
- Dense query 17.9 ms vs TF-IDF 0.62 ms (Colab CPU)
