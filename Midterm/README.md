# Midterm · Chapters 1–9 · Customer Support Assistant

**Student:** Nguyen Tien Viet Hung · K10

| Deliverable | File |
|---|---|
| Written technical report | `K10_Midterm_Nguyen_Tien_Viet_Hung_Report.pdf` (+ `.docx`) |
| Slides (16) | `K10_Midterm_Nguyen_Tien_Viet_Hung_Slides.pptx` (+ PDF export; speaker notes included) |
| Evidence | this repository (W1–W4, W6, W7) + `evidence/` below |

## evidence/
- `ch7_text_pipeline_midterm.ipynb` — Chapter 7 pipeline applied to my W2 knowledge base (built for the midterm because my
  Ch7 HW01/HW02 files are not yet in the repo). Reads `../../W2/data`, writes `ch7_outputs/` (sentence records, failure log, summary).
- `ch6/` — my executed run of the Chapter 6 deep-learning notebook (MLP vs LR/RF), saved checkpoint, preprocessing and test metrics.

`figures/` holds every chart and diagram used in the report and slides (`.dot` sources included).

## Evidence integrity
All data is synthetic (my W2 ShopNova data, seed 2026, and course notebook data). Ch8 dense retrieval = MiniLM
(`all-MiniLM-L6-v2`), run in Google Colab on the notebook's synthetic corpus. Ch9 = mock adapter. RAG, UI and deployment are **future work**, not delivered.
