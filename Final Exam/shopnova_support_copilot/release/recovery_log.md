# Recovery log (simulation on a disposable copy)

Run: 2026-12-30T09:53:36+00:00 · command: `python release/recovery_check.py`

| Check | Result |
|---|---|
| healthy start | PASS |
| missing database gives a clear error, not an answer | PASS |
| same request, same output after restore | PASS |
| account and saved note survive a restart | PASS |

## 1. Before: database created, clean start

```text
exit 0
READY: sqlite, data/db/shopnova.db
  Users: 0 rows
  Policies: 20 rows
  PolicySentences: 89 rows
  PolicyExceptions: 29 rows
  PolicyDecisions: 9 rows
  PolicyConditions: 17 rows
  Tickets: 3 rows
  Notes: 0 rows
  UsageEvents: 0 rows
exit 0
HEALTHY v1.3.0 database=sqlite policies=20
known request -> answer | KB-001 · Return policy · ¶1 · v3.1 | Customers can return most items within 30 days of delivery. [S1] Final-sale items, gift cards and personalised products cannot be returned. [S1]
exit 0
page started: *ShopNova* Support Copilot
```

## 2. Database file renamed (simulated fault)

```text
exit 1
UNHEALTHY: DatabaseError: The database file is missing. Restore it, or run: python db/setup_db.py
exit 0
page error shown: The Support Copilot is currently unavailable. Check the database and the config.
```

## 3. File restored, app restarted

```text
exit 0
HEALTHY v1.3.0 database=sqlite policies=20
known request -> answer | KB-001 · Return policy · ¶1 · v3.1 | Customers can return most items within 30 days of delivery. [S1] Final-sale items, gift cards and personalised products cannot be returned. [S1]
exit 0
page started: *ShopNova* Support Copilot
```

## 4. Account and note saved, then read by a new process

```text
exit 0
saved 1 account and 1 preference
exit 0
after restart: drill ['Answer in bullet points']
```
