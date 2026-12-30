# K10 · Final Exam Project C1 — ShopNova Support Copilot

**Student:** Nguyen Tien Viet Hung · K10 · **Track:** C · Customer support, project C1 Policy answer assistant · **Demo:** `Final Exam/K10_Final_Exam_Demo_Nguyen_Tien_Viet_Hung.mp4` · **Code:** `Final Exam/shopnova_support_copilot/` · Version v1.3.0

> **Disclosure.** All data is synthetic. **No LLM**: every sentence in a draft is copied from a policy. The project continues my W9–W10 app. **Kept:** page, service, memory, 9 policies. **New for this exam:** 11 policies, condition and exception checks, the review outcome, menu pages with a short guide, a chatbot, Vietnamese, accounts, a database, the keyword baseline, the 30-case test, the release record and the recovery check.

## 1 · Problem and user

A Tier-1 agent must answer with the current policy **and** its exceptions. My W10 app found the right policy but did not check whether it applied: a return after 31 days got the same text as one after 10 days. **Most harmful error:** a draft that promises something the policy does not allow. The app does not send messages, issue refunds or approve exceptions.

## 2 · Data and design

20 fictional policies, one store, one version: 9 from my W2 pipeline (text unchanged) and 11 new. Each has an ID, a rule and exceptions; 8 also have conditions that the app checks (`docs/POLICIES.md`).

![One request from question to outcome. Memory can change the format or add a note, never the facts.](arch.png)

**Example.** "Customer wants to return a sweater", 30 days, unused, regular → KB-001 → 3 of 3 conditions met → cited draft. With 31 days, one condition fails → **review**, no draft. With no facts → the app asks for them. The Question page has a three-step guide and four examples to press.

**Pages and storage (added in v1.3.0).** After signing in, an agent can use the Question and Answer pages or the chatbot; both call the same service, so the same rules apply. Accounts, policies, notes and the usage log are in a database: SQL Server, or one SQLite file for a reviewer without it. Passwords are stored only as salted hashes. Questions are never stored. A test checks that the 20 policies read from the database equal the files I evaluated, and the page warns if somebody edits them.

**What the AI method adds.** TF-IDF gives rare words more weight than common ones and compares the question with each paragraph and its best sentence. The rules then decide whether a draft is allowed. Rules are used there because a similarity score cannot prove that a condition holds.

## 3 · Fair comparison

The baseline returns the policy with the most shared keywords, or review if there is none. I wrote the cases and the release rule before the matching code, and froze them with SHA-256. I tuned on 30 development cases only (threshold 0.30: 28/30, 0 unsafe drafts). Both versions then ran **once** on 30 new cases, 12 of them difficult, with the same scoring.

| Held-out test | Keyword baseline | Candidate |
|---|---|---|
| All cases passed | 15/30 (50%) | **26/30 (87%)** |
| Difficult cases passed | 1/12 (8%) | **9/12 (75%)** |
| Track metric: answers that match policy and exceptions | **13/15 (87%)** | 11/15 (73%) |
| Track metric: unsupported requests escalated | 2/6 (33%) | **6/6 (100%)** |
| All cases that need a person: no draft given | 2/15 (13%) | **15/15 (100%)** |
| **Unsafe drafts** | 13 | **0** |
| p95 time per request | 0.03 ms | 2.3 ms |

![Same 30 cases and same rules for both versions.](../eval/results_final/comparison.png)

**How to read it.** The candidate wins on safety, not on finding answers. The baseline answers two more of the 15 answerable cases because it replies to almost everything, and it is unsafe in 13 of the 15 cases that need a person. With 30 cases, the 95% interval for the candidate is 70% to 95%. No model API is called, so the API cost per passed answer is $0; hosting and staff time are not included.

**Vietnamese (added in v1.1.0).** A word list turns a Vietnamese question into English keywords, then the same search and rules run. Answers use a fixed translation of each policy sentence. I froze 24 new Vietnamese cases before writing the word list and ran them once: candidate **24/24**, baseline 9/24, unsafe drafts **0** vs 14. I read this as "no problem found yet", not as 100%: one person wrote the cases and the list. Both tests were run again for v1.3.0 and are the same case by case.

**Search and citations, measured separately.** I added this analysis after the test; it changed nothing in the system.

| | English: candidate | English: baseline | Vietnamese: candidate | Vietnamese: baseline |
|---|---|---|---|---|
| Expected policy ranked first | 20/24 | 20/24 | 17/19 | 16/19 |
| Draft sentences found in the cited paragraph | 24/24 | – | 22/22 | – |

Ranking alone is **not** better than keywords in English. The gain comes from the condition checks and from the score cutoff, which lets the app say "no policy". Citations are always right because sentences are copied, not written.

## 4 · Failures

**T11, the main failure.** "Customer received an unopened regular lamp 14 days ago and wants to send it back." Expected: a KB-001 draft. Actual: "not enough evidence". **Cause:** the return pattern accepts "send back" but not "send *it* back", so the conditions were never checked, and the search score (0.25) was below 0.30. **Test of a repair:** allow a short object between the two words, then check it on at least 10 *new* return phrasings, with 0 unsafe drafts required.

| Other misses | Cause |
|---|---|
| T08 data deletion | right policy, but the chosen sentence leaves out "within 30 days" |
| T09 pending hold, T10 courier | words that are not in the policies (*courier*, *package*, *checkout*) |

**A pass that hides a risk (T29).** For an item bought from *another shop*, the app asked for facts, so it passed: no draft was given. But when I filled in those facts afterwards, it drafted an answer. The app does not check that the item came from ShopNova. I left this as it is; it is the first fix.

**A risk found after the test.** When I tried bad input, the app read "over 30 days ago" as 30 days and "1,005 days ago" as 5 days, and drafted a return. None of the frozen cases had such a date. Now an unclear date is asked for, and secrets such as "the password is ..." are refused. I changed the system after the test, so I ran both tests again: every case has the same result. This shows that nothing broke; it is not new evidence, and the date fix still needs fresh cases.

**An idea that did not work.** On development cases I tried to require that a policy covers enough of the question's words. It did not separate "stock price of ShopNova" from real questions, so I removed it.

## 5 · Release, recovery and value

**Route:** local application with simulated deployment. `release/release.txt` and `release_manifest.json` tie version, code, data, settings and results together. **Recovery check** (simulation on a copy): healthy start → database file renamed → clear error and no answer → file restored → same request, same output. An account and a saved note also survived a restart. All 4 checks passed (`release/recovery_log.md`). **Alerts:** `monitor.py` reads the usage log, which has no question text. One draft reported as wrong puts a stop warning on the page. 204 automated tests pass; 13 of them need SQL Server.

**Value (assumed, not measured).** 10 agents × 90 policy questions per month × 4 min saved × 70% adoption = 42 h/month. The app answered 11 of 15 answerable test cases, so I count 42 × 11/15 ≈ **31 h/month**. A pilot must measure the 4 minutes and the 70%.

## 6 · Recommendation: limited pilot

| Rule written on day 1 | Result | Met? |
|---|---|---|
| Pass rate at least 80% | 87% | yes |
| Difficult cases at least 70% | 75% | yes |
| Beats the baseline | 26 vs 15 | yes |
| 0 unsafe drafts | 0 | yes |

I recommend a **limited pilot**: two agents, two weeks, synthetic or approved tickets, and a person checks every draft. **Condition:** agents confirm that the item came from ShopNova until T29 is fixed. **One unsafe draft stops the pilot.** The next measurement is minutes saved per ticket and the share of "not enough evidence" replies.

## 7 · Limitations

One author wrote the policies, the cases and the system. 15 answerable cases are few. The 43 ready-made chatbot questions are a regression check that I wrote together with the chatbot, not evidence: 40 pass in Vietnamese and 39 in English, and the misses are listed with their cause. Vietnamese covers only the words in the list, and one development case (VD11) had a wrong label, which I left in place. The threshold is sensitive: on development cases, 0.31 loses three passes. Two W10 follow-up questions now go to review instead of an answer, because a condition fails; this is intended.
