# W7 · Chapter 9 — Homework 02 (Sections 9.12–9.57): controlled generation

**Student:** Nguyen Tien Viet Hung · K10 · Track: Customer Support Assistant

| File | What it is |
|---|---|
| `K10_Ch09_HW02_Nguyen_Tien_Viet_Hung.ipynb` | Lab notebook, executed with outputs; my code cells are tagged `STUDENT TASK` |
| `K10_Ch09_HW02_Nguyen_Tien_Viet_Hung.pdf` / `.md` | Answer document (Parts A–E, maths by hand, reflection) |
| `prompts/` | Versioned prompts `technical_analysis_v1.1.txt` → `v1.2.txt` (my change) |
| `fig/` | Decoding, trust-boundary and service-architecture diagrams, charts, test screenshot |

## Disclosure
Generation uses the notebook's **MockGenerationModel** (CPU, no API key). All evaluation numbers are **SIMULATED** and measure the
validation/retry harness, not LLM quality. The optional local Qwen2.5-0.5B run was not executed. No keys or secrets are stored.

## Key results
- Softmax z=[2,0,−1]: T=0.5 → [0.9796, 0.0179, 0.0024]; T=2 → [0.6285, 0.2312, 0.1402]
- Top-p 0.80 keeps 3 tokens (cumulative 0.83); context budget overflow detected (308 > 292)
- Mock eval (6 cases): first-pass validity 0.833 → final 1.0; category accuracy 0.833 (g006 valid JSON, wrong category)
- Bounded retry: always-invalid output fails explicitly after exactly MAX_RETRIES + 1 calls (checked for 0–3)
