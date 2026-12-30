# Recovery log (simulation on a disposable copy)

Run: 2026-12-30T06:58:37+00:00 · command: `python release/recovery_check.py`

| Check | Result |
|---|---|
| healthy start | PASS |
| missing file gives a clear error, not an answer | PASS |
| same request, same output after restore | PASS |
| saved memory survives a restart | PASS |

## 1. Before: clean start

```text
exit 0
HEALTHY v1.2.0 artifact=1f4050ec129487ad policies=20
known request -> answer | KB-001 · Return policy · ¶1 · v3.1 | Customers can return most items within 30 days of delivery. [S1] Final-sale items, gift cards and personalised products cannot be returned. [S1]
exit 0
page started: ShopNova Support Copilot
```

## 2. Policy file renamed (simulated fault)

```text
exit 1
UNHEALTHY: FileNotFoundError: Required knowledge-base artifact is missing
exit 0
page error shown: The Support Copilot is currently unavailable. Check the knowledge-base artifact and config.
```

## 3. File restored, app restarted

```text
exit 0
HEALTHY v1.2.0 artifact=1f4050ec129487ad policies=20
known request -> answer | KB-001 · Return policy · ¶1 · v3.1 | Customers can return most items within 30 days of delivery. [S1] Final-sale items, gift cards and personalised products cannot be returned. [S1]
exit 0
page started: ShopNova Support Copilot
```

## 4. Memory saved, then read by a new process

```text
exit 0
saved 1 preference
exit 0
after restart: ['Answer in bullet points']
```
