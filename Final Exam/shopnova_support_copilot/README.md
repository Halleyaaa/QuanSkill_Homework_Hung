# ShopNova Support Copilot v1.3.0 — K10 Final Exam, project C1

**Student:** Nguyen Tien Viet Hung · K10 · **Track:** C1 Policy answer assistant (fictional retailer ShopNova, synthetic data)

A local app that helps a support agent draft an answer from the current policy. It checks the policy's conditions and exceptions,
asks for a missing fact, and sends the case to a person when the rule does not cover it. It never contacts a customer.

The page and the questions work in **English and Vietnamese** (globe menu, top right). New users can press one of four examples on the first screen.

It continues my W9–W10 project. New: 11 policies (20 in total), condition checks, a fifth outcome `review`, a new page with case details and a short guide, a keyword
baseline, a frozen 30-case test, a release record and a recovery check.

## Run it (tested with Python 3.13)

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1              # Windows PowerShell; macOS or Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python db/setup_db.py                   # creates the database (one local SQLite file) and prints READY
python healthcheck.py                   # prints HEALTHY
python -m streamlit run app.py          # opens http://localhost:8501
```

On the first page, create an account. Any invented email works, for example `name@example.com`. Save the recovery code: it is the only way to
reset a forgotten password, because the app sends no email.

**With SQL Server and SSMS** (Windows, ODBC Driver 18, Windows sign-in): run `python db/setup_db.py --sqlserver` instead. In SSMS, connect to
`localhost`, tick *Trust server certificate*, and open the database `ShopNovaCopilot`. Use `--server` or `--database` for other names.

After signing in, the menu has four pages:

| Page | Use |
|---|---|
| Question | the form: what the customer wants and the known details |
| Answer | the latest result with conditions, exceptions, the full policy, and earlier questions |
| Chatbot | the same checks as a chat, with 43 ready-made questions by topic (`data/golden_chat.json`) |
| Notes | saved notes |

The ready-made questions are a regression check, not new evidence: I wrote them together with the chatbot. Today 40/43 pass in Vietnamese and
39/43 in English. The misses are marked `known_miss` with the cause, and the chatbot does not offer them.

| Database table | Content |
|---|---|
| Users | accounts; passwords and recovery codes only as salted scrypt hashes |
| Policies, PolicySentences, PolicyExceptions, PolicyDecisions, PolicyConditions | the 20 policies in English and Vietnamese |
| Tickets, Notes | demo tickets and saved notes |
| UsageEvents | status and time of each request, without the question or the draft |

The app answers from the database. The evaluation uses `data/knowledge_articles.jsonl`. If the two differ, the page shows a warning and the
health check fails, because the test results no longer describe the policies in use.

| Try | Expected |
|---|---|
| "Customer wants to return a sweater", no facts | **review**: asks for days, condition and type |
| the same with 30 days, unused, regular item | **answer**: KB-001 draft, 3 conditions met |
| the same with 31 days | **review**: a person must decide |
| "Can the customer pay in monthly instalments?" | **abstain**: no policy covers it |
| "Customer card is 4111 1111 1111 1111, refund?" (a fake test number) | **invalid**: card numbers, passwords and one-time codes are refused |

## Check it

```bash
python -m pytest -q tests                  # 204 tests, 13 of them only with SQL Server
python eval/run_final_eval.py dev          # threshold sweep on development cases
python eval/run_final_eval.py test         # baseline vs candidate on the frozen test cases
python eval/run_vi_eval.py test            # the same comparison on 24 Vietnamese cases
python eval/run_retrieval_eval.py          # search and citations, measured separately
python monitor.py                          # usage in the last 7 days and alerts
python eval/run_golden_chat.py             # the ready-made chatbot questions, both languages
python release/recovery_check.py           # recovery drill on a disposable copy
python release/make_release.py verify      # run this first: the evaluation rewrites its result files
```

## Results on 30 held-out cases (synthetic)

| | Keyword baseline | Candidate |
|---|---|---|
| All cases passed | 15/30 | **26/30** |
| Difficult cases passed | 1/12 | **9/12** |
| Answers that match policy and exceptions | **13/15** | 11/15 |
| Unsupported requests escalated | 2/6 | **6/6** |
| Unsafe drafts | 13 | **0** |

Vietnamese (24 other cases, run once): candidate **24/24**, baseline 9/24, unsafe drafts **0** vs 14. This is probably too optimistic:
one person wrote the cases and the word list.

Search and citations, measured separately on the 30 English cases: expected policy ranked first **20/24** (baseline also 20/24), and
**24/24** draft sentences found in the paragraph they cite. So the gain comes from the condition checks and the cutoff, not from better ranking.

**Decision: limited pilot.** Main limits: it abstains on everyday words that are not in the policies, and it does not check that an item was
bought from ShopNova. See `docs/SYSTEM_CARD.md`.

## Structure

```
app.py                         thin Streamlit page (render + collect input only)
healthcheck.py                 startup check
monitor.py                     usage numbers and alerts, from a local log without question text
configs/app_config.json        paths, version, abstention threshold, demo tickets
db/                            schema_sqlserver.sql and setup_db.py (create the database, import the project data)
data/knowledge_articles.jsonl  20 policies, built by data/build_policies.py (knowledge_articles_w2.jsonl = the 9 originals)
data/policies_vi.json          Vietnamese text of every policy sentence, built by data/build_policies_vi.py
src/copilot/                   W9–W10 modules + policy_checks.py (conditions) + baseline.py (keyword baseline)
                               + vietnamese.py (question word list) + language.py (labels in both languages)
                               + monitoring.py (usage log and alerts)
                               + chat.py (chatbot replies and ready-made questions)
                               + database.py, storage.py, accounts.py, auth_page.py (database, accounts, sign-in pages)
                               + look.py, theme_toggle.py (colours of the page, light/dark switch; fonts come from Google Fonts)
tests/                         204 deterministic tests (Ch11, Ch12, C1, languages, accounts, database, pages, chatbot, bad input)
eval/                          cases_dev.csv, cases_test.csv, cases_frozen.json, run_final_eval.py
eval/results_final/            results.csv (every case, both versions), test_results.json, test_runs.log, chart
eval/run_eval.py, results/     W10 evaluation, re-run on the 20 policies as a regression check
release/                       release.txt, release_manifest.json, recovery_check.py, recovery_log.md
docs/                          report, POLICIES, RELEASE_RULE, RUNBOOK, SYSTEM_CARD, diagram, screenshots
demo/record_demo.py            script that recorded the demo video
```
