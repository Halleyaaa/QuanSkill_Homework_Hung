"""Build data/knowledge_articles.jsonl (20 policies) and docs/POLICIES.md.

  * 9 policies come from my Week 2 pipeline (data/knowledge_articles_w2.jsonl). Their body text is copied unchanged;
    I only add the fields the exam asks for: `rule`, `exceptions` and, where a case can be checked, `decisions`.
  * 11 policies (KB-015 to KB-025) are new, fictional, and written for the final exam.
    KB-009 and KB-011 to KB-014 are not reused: Week 2 quarantined or flagged those IDs.

Run:  python data/build_policies.py
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY_SET = "final-v1.0"

EXCLUDED_RETURN = ["final_sale", "gift_card", "personalised"]


def cond(fact, op, value, text):
    return {"fact": fact, "op": op, "value": value, "text": text}


# ---------------------------------------------------------------- fields added to the 9 Week 2 policies
EXTRA = {
    "KB-001": {
        "rule": "Most items can be returned within 30 days of delivery if unused and in the original packaging.",
        "exceptions": ["Final-sale items, gift cards and personalised products cannot be returned.",
                       "Damaged on arrival: a photo is needed within 48 hours of delivery (damage claim, not a return)."],
        "decisions": [
            {"action": "damage claim", "intent": r"\b(damaged?|broken|cracked|smashed)\b", "conditions": [
                cond("days_since_delivery", "<=", 2, "reported within 48 hours of delivery")]},
            {"action": "return", "intent": r"\b(return\w*|send\w* back|sent back)\b", "conditions": [
                cond("days_since_delivery", "<=", 30, "within 30 days of delivery"),
                cond("item_condition", "in", ["unused"], "unused and in original packaging"),
                cond("item_type", "not_in", EXCLUDED_RETURN, "not final-sale, gift card or personalised")]}]},
    "KB-002": {"rule": "Refunds are issued after inspection: card 5 to 10 business days, e-wallet 1 to 3, store credit immediately.",
               "exceptions": ["Approved more than 10 business days ago and not received: escalate to Finance Ops."]},
    "KB-003": {"rule": "Standard delivery 2 to 4 business days in Hanoi and Ho Chi Minh City, 3 to 6 elsewhere; express 1 to 2 in major cities.",
               "exceptions": ["Orders placed after 15:00 are processed on the next business day.",
                              "No movement for more than 3 business days: open a carrier investigation."]},
    "KB-004": {
        "rule": "Electronics have a 12-month warranty from the delivery date for manufacturing defects.",
        "exceptions": ["Accidental damage, water damage and normal wear are not covered."],
        "decisions": [{"action": "warranty claim", "intent": r"\b(warranty|repair\w*|defect\w*|fault\w*)\b", "conditions": [
            cond("days_since_delivery", "<=", 365, "within 12 months of delivery"),
            cond("item_condition", "not_in", ["accidental_damage"], "not accidental or water damage"),
            cond("item_type", "in", ["electronics"], "electronics")]}]},
    "KB-005": {
        "rule": "An order can be changed or cancelled free of charge until it is packed.",
        "exceptions": ["After packing, an address change needs a carrier redirect request and is not guaranteed."],
        "decisions": [{"action": "change or cancellation", "intent": r"\b(cancel\w*|change\w*)\b", "conditions": [
            cond("order_status", "in", ["not_packed"], "order not packed yet")]}]},
    "KB-006": {"rule": "Customers reset the password from the sign-in page; the link is valid for 30 minutes.",
               "exceptions": ["No access to the registered email: verify the last order number and delivery postcode first."]},
    "KB-007": {"rule": "A failed payment creates no order; an authorisation hold is released within 7 business days.",
               "exceptions": ["Two paid orders: cancel the duplicate, then the refund timeline in KB-002 applies."]},
    "KB-008": {"rule": "Standard delivery is free above 500,000 VND, otherwise 30,000 VND; express is 60,000 VND.",
               "exceptions": ["Shipping fees are refunded only when the whole order is returned because of a ShopNova error."]},
    "KB-010": {"rule": "Gift cards are valid for 24 months from purchase for any product.",
               "exceptions": ["They cannot be exchanged for cash or returned."]},
}

# ---------------------------------------------------------------- 11 new fictional policies
NEW = [
    dict(kb_id="KB-015", title="Exchange for another size or colour", category="exchange", owner="Policy Team",
         body="Customers can exchange an item for another size or colour within 30 days of delivery. The item must be unused and "
              "in its original packaging. Each item can be exchanged once.\n\n"
              "Final-sale items, gift cards and personalised products cannot be exchanged. If the new size or colour is out of "
              "stock, the agent offers a normal return instead.",
         rule="One exchange per item within 30 days of delivery if unused and in the original packaging.",
         exceptions=["Final-sale items, gift cards and personalised products cannot be exchanged.",
                     "Out of stock: offer a normal return instead."],
         decisions=[{"action": "exchange", "intent": r"\b(exchang\w*|swap\w*)\b", "conditions": [
             cond("days_since_delivery", "<=", 30, "within 30 days of delivery"),
             cond("item_condition", "in", ["unused"], "unused and in original packaging"),
             cond("item_type", "not_in", EXCLUDED_RETURN, "not final-sale, gift card or personalised")]}]),
    dict(kb_id="KB-016", title="Price adjustment", category="price_adjustment", owner="Finance Ops",
         body="If ShopNova lowers the price of an item within 7 days of purchase, the customer can ask for the difference as "
              "store credit. The agent compares the paid price with the current price on the product page.\n\n"
              "Final-sale items and gift cards are not eligible for a price adjustment. Prices from other shops are never matched.",
         rule="Price drop within 7 days of purchase: the difference is given as store credit.",
         exceptions=["Final-sale items and gift cards are not eligible.", "Prices from other shops are never matched."],
         decisions=[{"action": "price adjustment", "intent": r"\b(price\w*|cheaper|difference)\b", "conditions": [
             cond("days_since_purchase", "<=", 7, "within 7 days of purchase"),
             cond("item_type", "not_in", ["final_sale", "gift_card"], "not final-sale or gift card")]}]),
    dict(kb_id="KB-017", title="Missing or wrong item in the parcel", category="missing_item", owner="Logistics",
         body="If an item is missing from the parcel or the wrong item was sent, the customer reports it within 7 days of "
              "delivery with a photo of the parcel and the packing slip. The agent opens a missing-item case and ShopNova sends "
              "the correct item free of charge.\n\n"
              "Reports made after 7 days need a team lead decision. The customer keeps the wrong item until the carrier collects it.",
         rule="Report within 7 days of delivery with a photo of the parcel and packing slip; the correct item is sent free.",
         exceptions=["Reports made after 7 days need a team lead decision."],
         decisions=[{"action": "missing-item case", "intent": r"\b(missing|wrong|incomplete)\b", "conditions": [
             cond("days_since_delivery", "<=", 7, "reported within 7 days of delivery")]}]),
    dict(kb_id="KB-018", title="Promo codes", category="promotion", owner="Marketing",
         body="One promo code can be used per order. The code is entered at checkout before payment and cannot be added after "
              "the order is placed.\n\n"
              "Promo codes do not apply to gift cards or final-sale items. Agents cannot create or give out promo codes.",
         rule="One promo code per order, entered at checkout before payment.",
         exceptions=["Not valid for gift cards or final-sale items.", "Agents cannot create or give out codes."]),
    dict(kb_id="KB-019", title="Loyalty points", category="loyalty", owner="Marketing",
         body="Members earn 1 loyalty point for every 10,000 VND spent. Points are added 7 days after delivery and expire 12 "
              "months after they are earned.\n\n"
              "Points are not earned on shipping fees or gift cards. Points cannot be converted to cash or moved to another account.",
         rule="1 point per 10,000 VND, added 7 days after delivery, expiring after 12 months.",
         exceptions=["No points on shipping fees or gift cards.", "Points cannot be converted to cash or transferred."]),
    dict(kb_id="KB-020", title="Cash on delivery", category="payment", owner="Finance Ops",
         body="Cash on delivery is available for orders up to 5,000,000 VND within Vietnam. The customer pays the carrier in cash "
              "when the parcel arrives.\n\n"
              "Gift cards and personalised products must be paid online. After two refused cash-on-delivery parcels, the "
              "account can only pay online.",
         rule="Available for orders up to 5,000,000 VND within Vietnam.",
         exceptions=["Gift cards and personalised products must be paid online.",
                     "After two refused parcels the account can only pay online."]),
    dict(kb_id="KB-021", title="Failed delivery attempts", category="delivery_time", owner="Logistics",
         body="The carrier tries to deliver a parcel 3 times. After the third failed attempt the parcel is kept at the local depot "
              "for 5 business days, where the customer can collect it.\n\n"
              "If nobody collects the parcel, it goes back to the warehouse and the order is refunded without the shipping fee.",
         rule="Three delivery attempts, then the parcel is kept at the depot for 5 business days.",
         exceptions=["Not collected: the order is refunded without the shipping fee."]),
    dict(kb_id="KB-022", title="Pre-orders", category="pre_order", owner="Policy Team",
         body="A pre-order is charged when it is placed. The release date on the product page is an estimate and can move.\n\n"
              "If the release date moves by more than 14 days, the customer can choose to wait or get a full refund.",
         rule="Pre-orders are charged when placed; the release date is an estimate.",
         exceptions=["Release date moved by more than 14 days: the customer can wait or get a full refund."]),
    dict(kb_id="KB-023", title="VAT invoice", category="invoice", owner="Finance Ops",
         body="Customers can request a VAT invoice within 7 days of purchase. They provide the company name, the tax code and the "
              "order number, and the invoice is emailed within 2 business days.\n\n"
              "An issued invoice cannot be changed. Requests made after 7 days need a Finance Ops decision.",
         rule="VAT invoice on request within 7 days of purchase; emailed within 2 business days.",
         exceptions=["An issued invoice cannot be changed.", "Requests made after 7 days need a Finance Ops decision."],
         decisions=[{"action": "VAT invoice", "intent": r"\b(invoice\w*|vat)\b", "conditions": [
             cond("days_since_purchase", "<=", 7, "within 7 days of purchase")]}]),
    dict(kb_id="KB-024", title="Appliance installation", category="installation", owner="Logistics",
         body="Installation is free for large appliances if the customer books it within 14 days of delivery. The technician "
              "calls the customer one day before the visit.\n\n"
              "Wall mounting, gas connections and removal of old appliances are not included.",
         rule="Free installation of large appliances if booked within 14 days of delivery.",
         exceptions=["Wall mounting, gas connections and removal of old appliances are not included."],
         decisions=[{"action": "free installation", "intent": r"\binstall\w*\b", "conditions": [
             cond("days_since_delivery", "<=", 14, "booked within 14 days of delivery"),
             cond("item_type", "in", ["large_appliance"], "large appliance")]}]),
    dict(kb_id="KB-025", title="Personal data deletion", category="privacy", owner="Privacy Team",
         body="A customer can ask ShopNova to delete their account and personal data. The agent verifies the account and forwards "
              "the request to the Privacy Team, which completes it within 30 days.\n\n"
              "Accounts with an unpaid order or an open warranty case are deleted only after that case is closed. Invoices are "
              "kept for as long as the law requires.",
         rule="The agent verifies the account and forwards the request; the Privacy Team completes it within 30 days.",
         exceptions=["Unpaid order or open warranty case: deleted only after that case is closed.",
                     "Invoices are kept for as long as the law requires."]),
]


def build():
    out = []
    for line in (ROOT / "data/knowledge_articles_w2.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            a = json.loads(line)
            out.append({**a, **EXTRA[a["kb_id"]], "origin": "Week 2 pipeline (body unchanged)"})
    for p in NEW:
        out.append({"approved": True, "version": "1.0", "last_reviewed": "2026-12-30",
                    "n_paragraphs": p["body"].count("\n\n") + 1, "word_count": len(p["body"].split()),
                    "content_sha256": hashlib.sha256(p["body"].encode("utf-8")).hexdigest(),
                    **p, "origin": "New for the final exam (fictional)"})
    for a in out:
        a["policy_set"] = POLICY_SET
        a.setdefault("decisions", [])
    assert len(out) == 20 and len({a["kb_id"] for a in out}) == 20
    return out


def catalogue(policies):
    rows = ["# ShopNova policy catalogue (20 policies)", "",
            f"Policy set `{POLICY_SET}` · one fictional store, one version · generated by `data/build_policies.py`.",
            "The 9 Week 2 bodies are unchanged; KB-015 to KB-025 are new.", "",
            "| ID | Policy | Origin | Conditions the app checks |", "|---|---|---|---|"]
    for a in policies:
        checks = "<br>".join(f"**{d['action']}**: " + "; ".join(c["text"] for c in d["conditions"])
                             for d in a["decisions"]) or "none (information only)"
        rows.append(f"| {a['kb_id']} | {a['title']} | {'W2' if a['origin'].startswith('Week') else 'New'} | {checks} |")
    for a in policies:
        rows += ["", f"## {a['kb_id']} · {a['title']} (v{a['version']})", "", f"**Rule.** {a['rule']}", "", "**Exceptions**", ""]
        rows += [f"- {e}" for e in a["exceptions"]]
        rows += ["", "**Full text (what the app quotes)**", ""] + [f"> {p}\n>" for p in a["body"].split("\n\n")]
    return "\n".join(rows) + "\n"


if __name__ == "__main__":
    policies = build()
    with open(ROOT / "data/knowledge_articles.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for a in policies:
            f.write(json.dumps(a, ensure_ascii=False, sort_keys=True) + "\n")
    with open(ROOT / "docs/POLICIES.md", "w", encoding="utf-8", newline="\n") as f:
        f.write(catalogue(policies))
    print(len(policies), "policies written;", sum(bool(a["decisions"]) for a in policies), "with checkable conditions")
