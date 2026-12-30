# System card · ShopNova Support Copilot v1.3.0

| | |
|---|---|
| **Purpose** | Help a Tier-1 support agent draft an answer that matches the current ShopNova policy and its exceptions |
| **Not for** | Sending messages, issuing refunds, approving exceptions, legal advice, real customers or real policies |
| **Method** | TF-IDF search over 20 policies, then plain rules for 8 of them. Extractive text, no language model |
| **Languages** | English and Vietnamese. Vietnamese questions become English keywords through a word list; answers use a fixed translation of each policy sentence. The English text is the official one |
| **Data** | Fictional. 9 policies from my Week 2 pipeline, 11 written for this exam. One store, one policy version |
| **Storage** | SQL Server or a SQLite file: accounts, policies, notes and a usage log. Questions and drafts are not stored |
| **Human control** | Every output is a draft or a review request. The agent decides and sends |
| **Evidence shown** | Policy ID, paragraph, version, the full policy text, each condition with its value, and the exceptions |

## Measured on 30 held-out cases (synthetic, one author)

| | Keyword baseline | v1.3.0 |
|---|---|---|
| All cases passed | 15/30 | **26/30** (95% Wilson interval 70% to 95%) |
| Difficult cases passed | 1/12 | **9/12** |
| Answers that match policy and exceptions | **13/15** | 11/15 |
| Cases that needed a person: no draft given | 2/15 | **15/15** |

**Vietnamese, 24 other cases:** v1.3.0 24/24, baseline 9/24, unsafe drafts 0 vs 14. One person wrote the cases and the word list, so real
questions will do worse. The translations have not been checked by a second person.

**Search and citations, measured separately (English / Vietnamese):** expected policy ranked first 20/24 and 17/19; keyword baseline 20/24
and 16/19. Draft sentences found in the cited paragraph 24/24 and 22/22.

## Known limits

- **The accounts are for a local demo.** Anybody who can open the page can register. There are no roles and no email check.
- **The chatbot is not a language model.** It joins a short reply with the question before it, and only for the details it asked for.
- **Search alone is not better than keywords.** The gain comes from the condition checks and the cutoff.
- **It answers less often than the baseline.** Everyday words that are not in the policies ("courier", "send it back") make it abstain.
- **Scope of a request is not checked.** For "return an item bought from another shop" it asks for facts. If the agent fills them in, it
  drafts an answer, which is wrong. The agent must notice this. This is the first fix before a wider pilot.
- Only 8 policies have checked conditions. For the other 12 it shows the exceptions and the agent must check them.
- **Vietnamese covers only the words in the list.** Text without accents is less certain: "doi" can mean *exchange* or *ask for* (case VT14
  was sent to a person without the right policy).
- Saved notes in Vietnamese are stored, but a ticket note is shown again only when it shares English words with the question.
- Facts are typed by the agent or read by simple patterns. The app cannot verify them. An unclear date ("over 30 days ago") is asked for, but
  "about 30 days ago" is read as 30.
- The cases and the system have the same author, so real tickets will probably be harder.

## Privacy

Card numbers, passwords and one-time codes are refused before search. The browser loads the page fonts from Google Fonts. Logs, including the usage log in the database, have no question text. Passwords and recovery codes are stored
only as salted scrypt hashes, and five wrong tries lock an account for 15 minutes. A chat is lost on reload, on purpose. Memory refuses card numbers, emails, phone
numbers, national ID numbers and codes, but this small filter is not a complete personal-data scanner.
