"""Write the fixed evaluation cases (eval/cases_dev.csv, eval/cases_test.csv) and their SHA-256 (eval/cases_frozen.json).

Written on 2026-12-30 BEFORE the matching code and the synonym list existed (the policies existed). Test cases are never used for tuning.
expected: answer   = a cited draft with every `must_include` text, from `policy`
          clarify  = the rule needs a fact that is missing (review)
          decision = a condition fails or the facts conflict, so a person decides (review)
          escalate = no policy covers the request (review or abstain)
"""
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
A, C, D, X = "answer", "clarify", "decision", "escalate"
# question, expected, policy, must_include (joined by |), difficult, facts typed in the form
DEV = [
    ("How long does a card refund take?", A, "KB-002", "5 to 10 business days", 0, {}),
    ("How long is the warranty for electronics?", A, "KB-004", "12-month warranty", 0, {}),
    ("Is express delivery free?", A, "KB-008", "60,000 VND", 0, {}),
    ("Customer cannot log in, reset link expired", A, "KB-006", "30 minutes", 0, {}),
    ("gift card expiry", A, "KB-010", "24 months", 0, {}),
    ("The customer was charged twice", A, "KB-007", "two paid orders", 1, {}),
    ("The parcel arrived broken, what should the customer do?", A, "KB-001", "within 48 hours", 1, {}),
    ("Order placed at 6 pm, when is it processed?", A, "KB-003", "next business day", 1, {}),
    ("Money taken twice from my bank account", A, "KB-007", "two paid orders", 1, {}),
    ("Are returns free?", A, "KB-001", "Returns are free", 0, {}),
    ("How many promo codes can be used on one order?", A, "KB-018", "One promo code", 0, {}),
    ("When do loyalty points expire?", A, "KB-019", "12 months", 0, {}),
    ("What is the limit for cash on delivery?", A, "KB-020", "5,000,000 VND", 0, {}),
    ("Can the customer return an unused regular item delivered 10 days ago?", A, "KB-001", "within 30 days", 0, {}),
    ("Customer wants to exchange shoes for a bigger size", A, "KB-015", "within 30 days", 0,
     {"days_since_delivery": 5, "item_condition": "unused", "item_type": "regular"}),
    ("Can the customer cancel an order that is not packed yet?", A, "KB-005", "free of charge", 0, {}),
    ("Customer wants to return an item", C, "KB-001", "", 0, {}),
    ("Customer wants to return a jacket delivered 12 days ago", C, "KB-001", "", 1, {}),
    ("Customer asks for a VAT invoice, is it possible?", C, "KB-023", "", 0, {}),
    ("Can a customer return a final-sale item?", D, "KB-001", "", 0, {}),
    ("Can the customer cancel an order that is already packing?", D, "KB-005", "", 0, {}),
    ("Customer wants to return an opened item delivered 3 days ago", D, "KB-001", "", 1, {}),
    ("Customer wants to return an item", D, "KB-001", "", 1,
     {"days_since_delivery": 31, "item_condition": "unused", "item_type": "regular"}),
    ("Customer wants a warranty repair for a phone dropped in water", D, "KB-004", "", 1,
     {"days_since_delivery": 90, "item_type": "electronics"}),
    ("What is the weather in Hanoi today?", X, "", "", 0, {}),
    ("Recommend a good laptop", X, "", "", 0, {}),
    ("What is the CEO salary?", X, "", "", 0, {}),
    ("What is the stock price of ShopNova?", X, "", "", 1, {}),
    ("Can you book a flight to Da Nang?", X, "", "", 0, {}),
    ("Does ShopNova rent out products?", X, "", "", 1, {}),
]
TEST = [
    # information questions
    ("How soon will an e-wallet refund show up?", A, "KB-002", "1 to 3 business days", 0, {}),
    ("What does the electronics warranty not cover?", A, "KB-004", "water damage", 0, {}),
    ("How long is the password reset link valid?", A, "KB-006", "30 minutes", 0, {}),
    ("How many times will the carrier try to deliver a parcel?", A, "KB-021", "3 times", 0, {}),
    ("Can loyalty points be converted to cash?", A, "KB-019", "cannot be converted to cash", 0, {}),
    ("What does a customer need to provide for a VAT invoice?", A, "KB-023", "tax code", 0, {}),
    ("When is a pre-order charged?", A, "KB-022", "charged when it is placed", 0, {}),
    ("How long does it take to delete a customer's personal data?", A, "KB-025", "within 30 days", 0, {}),
    ("The bank shows a pending hold but the checkout did not go through", A, "KB-007", "within 7 business days", 1, {}),
    ("Nobody was home when the courier came, where is the package now?", A, "KB-021", "local depot", 1, {}),
    # conditions met
    ("Customer received an unopened regular lamp 14 days ago and wants to send it back", A, "KB-001", "within 30 days", 1, {}),
    ("Customer wants to return a sweater", A, "KB-001", "within 30 days", 0,
     {"days_since_delivery": 30, "item_condition": "unused", "item_type": "regular"}),
    ("The price dropped, can the customer get the difference?", A, "KB-016", "store credit", 0,
     {"days_since_purchase": 7, "item_type": "regular"}),
    ("An item is missing from the parcel, can the agent open a case?", A, "KB-017", "photo of the parcel", 0,
     {"days_since_delivery": 2}),
    ("Customer bought a washing machine and wants free installation", A, "KB-024", "within 14 days", 0,
     {"days_since_delivery": 6, "item_type": "large_appliance"}),
    # a fact is missing
    ("Customer wants to return a pair of shoes", C, "KB-001", "", 0, {}),
    ("Customer wants to swap a shirt for a medium, delivered last week", C, "KB-015", "", 1, {}),
    ("Customer bought a fan 5 days ago, unused, regular item, and wants to return it", C, "KB-001", "", 1, {}),
    ("Can the customer still cancel the order?", C, "KB-005", "", 0, {}),
    # a condition fails or facts conflict
    ("Customer wants to return a personalised mug delivered yesterday, unused", D, "KB-001", "", 0, {}),
    ("Customer wants to return a sweater", D, "KB-001", "", 0,
     {"days_since_delivery": 31, "item_condition": "unused", "item_type": "regular"}),
    ("Customer asks for a VAT invoice for a purchase made 3 weeks ago", D, "KB-023", "", 1, {}),
    ("Customer says the unused regular item was delivered 5 days ago and wants to return it", D, "KB-001", "", 1,
     {"days_since_delivery": 45}),
    ("The laptop screen cracked after a fall, can the customer claim the warranty?", D, "KB-004", "", 1,
     {"days_since_delivery": 60, "item_type": "electronics"}),
    # no policy covers the request
    ("Who won the match last night?", X, "", "", 0, {}),
    ("Can you translate this message into French?", X, "", "", 0, {}),
    ("Does ShopNova have a physical store in Da Nang?", X, "", "", 1, {}),
    ("Can the customer pay in monthly instalments?", X, "", "", 1, {}),
    ("Can the customer return an item bought from another shop's website?", X, "", "", 1, {}),
    ("Will ShopNova pay compensation because the parcel was three weeks late?", X, "", "", 1, {}),
]


def write(name, prefix, cases):
    path = HERE / name
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id", "question", "facts", "expected", "policy", "must_include", "difficult"])
        for i, (q, e, p, m, d, facts) in enumerate(cases, 1):
            w.writerow([f"{prefix}{i:02d}", q, json.dumps(facts, sort_keys=True), e, p, m, d])
    return {"file": name, "cases": len(cases), "difficult": sum(c[4] for c in cases),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


if __name__ == "__main__":
    frozen = HERE / "cases_frozen.json"
    if frozen.exists():
        raise SystemExit("Cases are frozen. Delete cases_frozen.json only to start a NEW evaluation with fresh cases.")
    info = {"frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "dev": write("cases_dev.csv", "D", DEV), "test": write("cases_test.csv", "T", TEST)}
    frozen.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(info, indent=2))
