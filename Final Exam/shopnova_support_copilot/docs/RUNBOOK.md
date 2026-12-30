# Runbook · ShopNova Support Copilot v1.2.0

**Route:** local application with simulated deployment. One user, one computer, no cloud and no API key.

| Task | Command (run in `shopnova_support_copilot/`) |
|---|---|
| Health check (exit 0 = healthy) | `python healthcheck.py` |
| Start | `python -m streamlit run app.py`, then open http://localhost:8501 (Vietnamese: http://localhost:8501/?lang=vi) |
| Stop | Ctrl+C in the terminal |
| Check that the files are the released ones | `python release/make_release.py verify` |
| Recovery drill on a disposable copy | `python release/recovery_check.py` |

## If something goes wrong

| Signal | Likely cause | Action |
|---|---|---|
| Page says "currently unavailable" | policy file or config is missing or damaged | `healthcheck.py` names the error; restore the file from Git; reload; run the health check again |
| `verify` prints CHANGED | a file differs from the release | restore it from Git, or make a new release with fresh test cases |
| "could not complete this request" + Request ID | unexpected error in the service | find the request ID in the terminal log (it has no question text) |
| A draft was given when a person was needed | rule or retrieval error | **stop using the app** (see below) and record the case |

## Alerts

The page writes one line per request to `data/events/events.jsonl` (time, status, policy, latency; no question text).
`python monitor.py` checks the last 7 days and exits with 1 when an alert is active, so a scheduled task can run it.

| Alert | Limit | Action |
|---|---|---|
| A draft was reported as wrong (button under the draft) | 1 | The page shows a warning to everyone. Stop using drafts and record the case. After the review: `python monitor.py resolve` |
| No matching policy | more than 40% of requests | Add policies or search words, then test with fresh cases |
| Errors | more than 5% of requests | Find the request IDs in the terminal log |
| p95 time | more than 1000 ms | Check the computer, then restart the app |

The last three need at least 20 requests. The limits are my assumptions; a pilot should adjust them. Nothing is sent by email or chat.

## Roll back

The previous working version is `W9_W10/shopnova_support_copilot` (9 policies, no condition checks). Stop v1.2.0, start the app in
that folder, and ask "How long does a card refund take?" as a known check. It has no return-window checks, so agents must check
conditions by hand.

## After a policy change

Run `python data/build_policies.py`, then `python data/build_policies_vi.py`. The second one stops if a sentence has no Vietnamese
translation. A test also checks that both languages have the same numbers.

## Data

Saved memories are in `data/memory/memory_store.json`. They survive a restart and are not in Git. The usage log
is in `data/events/events.jsonl`. Copy both files to back them up.
