"""Policy conditions and exceptions (final exam, project C1).

Retrieval finds the policy. This module decides, with plain rules, whether a draft is allowed for the case:
  every condition holds      -> "eligible"  (a cited draft may be shown)
  a needed fact is unknown   -> "clarify"   (ask the agent for it)
  a condition fails, or the form and the question disagree -> "decision" (a person decides)
  the question only asks for information -> None (the cited answer is shown as before)
Facts come from the form or from simple patterns in the question. An unknown fact is never guessed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

FACT_LABEL = {"days_since_delivery": "Days since delivery", "days_since_purchase": "Days since purchase",
              "item_condition": "Item condition", "item_type": "Item type", "order_status": "Order status"}
FACT_OPTIONS = {
    "item_condition": {"unused": "Unused, original packaging", "opened": "Opened or used",
                       "defective": "Defective, no accident", "damaged": "Damaged on arrival",
                       "accidental_damage": "Accidental or water damage"},
    "item_type": {"regular": "Regular item", "electronics": "Electronics", "large_appliance": "Large appliance",
                  "final_sale": "Final sale", "gift_card": "Gift card", "personalised": "Personalised"},
    "order_status": {"not_packed": "Not packed yet", "packed": "Packing or later"},
}
NUMBER = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
          "eight": 8, "nine": 9, "ten": 10}
UNIT = {"day": 1, "week": 7, "month": 30, "year": 365}
AGO = re.compile(r"\b(\d{1,4}|" + "|".join(NUMBER) + r")\s+(day|week|month|year)s?\s+ago\b|\b(yesterday|today)\b", re.I)
EVENT = re.compile(r"\b(?:(deliver\w*|receiv\w*|arriv\w*|got)|(bought|purchas\w*|order(?:ed)?|paid))\b", re.I)
# "over 30 days ago", "1,005 days", "thirty-five days" or "4 weeks and 5 days": the number next to "days" is not the whole answer
UNSURE = re.compile(r"(?:\d[.,]|\d\s+|\d\s*[-–—]\s*|[-–—]|\b(?:over|more than|at least|under|less than|up to|within|not|or|to|than|"
                    r"(?:hundred|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|days?|weeks?|months?|years?)(?:\s+and)?)\s+)$", re.I)
OTHER_ACT = re.compile(r"\b(wants?|asks?|asked|needs?|says?|said|calls?|called|contact\w*|return\w*|exchang\w*|refund\w*|cancel\w*)\b", re.I)
PATTERNS = {   # first match wins, so the more specific pattern comes first
    "item_condition": [
        ("unused", r"\b(unused|unopened|never (?:been )?(?:used|opened|worn)|not (?:been )?(?:used|opened|worn)|still sealed)\b"),
        ("accidental_damage", r"\b(dropped|fell|fall|spill\w*|water|accident\w*)\b"),
        ("damaged", r"\b(damaged|broken|cracked|smashed)\b"),
        ("defective", r"\b(defect\w*|faulty|stopped working)\b"),
        ("opened", r"\b(opened|used|worn)\b")],
    "item_type": [
        ("final_sale", r"\bfinal[- ]sale\b"), ("gift_card", r"\bgift cards?\b"),
        ("personalised", r"\b(personali[sz]ed|engraved|custom[- ]made)\b"),
        ("large_appliance", r"\b(large appliance|washing machine|fridge|refrigerator|dishwasher|oven)\b"),
        ("electronics", r"\b(electronics?|laptop|phone|tablet|camera|headphones|tv)\b"),
        ("regular", r"\b(regular|full[- ]price)\b")],
    "order_status": [
        ("not_packed", r"\b(not (?:been )?packed|isn't packed|before (?:it is )?pack(?:ed|ing))\b"),
        ("packed", r"\b(packing|packed|shipped|in transit|on its way)\b")],
}
INFO = re.compile(r"^\s*(are|is|do|does|which|why|who)\b|\b(what|how|when|where)\b", re.I)
CASE = re.compile(r"\b(can|could|may|should)\b|\bcustomer\b.*\b(wants?|asks?|needs?|would like|bought|received|says)\b|"
                  r"\b(eligible|allowed|approve|possible)\b|\bi (want|need|would like)\b", re.I)


@dataclass
class PolicyOutcome:
    kind: str                                          # eligible | clarify | decision
    action: str
    checks: list[dict] = field(default_factory=list)   # {"text", "fact", "value", "state": ok|failed|missing|conflict}
    message: str = ""


def extract_facts(question: str) -> dict:
    """What the text states clearly. Unsure or contradicting dates are left out, so the app asks instead of guessing."""
    facts, times = {}, {}
    events = list(EVENT.finditer(question))
    for m in AGO.finditer(question):
        n = {"yesterday": 1, "today": 0}.get((m.group(3) or "").lower())
        if n is None:
            raw = m.group(1).lower()
            n = (int(raw) if raw.isdigit() else NUMBER[raw]) * UNIT[m.group(2).lower()]
        if not events:
            continue
        before = [e for e in events if e.end() <= m.start()]
        event = before[-1] if before else events[0]
        if m.group(3):                                  # "wants to return it today" does not say when it was received
            between = question[event.end():m.start()] if before else question[m.end():event.start()]
            if OTHER_ACT.search(between) or (not before and len(between.split()) > 1):
                continue
        unsure = UNSURE.search(question[:m.start()])
        times.setdefault("days_since_delivery" if event.group(1) else "days_since_purchase", set()).add(None if unsure else n)
    for fact, values in times.items():
        if len(values) == 1 and None not in values:
            facts[fact] = values.pop()
    for fact, patterns in PATTERNS.items():
        for value, pattern in patterns:
            if re.search(pattern, question, re.I):
                facts[fact] = value
                break
    if facts.get("item_condition") == "unused":         # "unused ... and is used": the less favourable statement counts
        rest = re.sub(PATTERNS["item_condition"][0][1], " ", question, flags=re.I)
        worse = [v for v, pattern in PATTERNS["item_condition"] if v in {"damaged", "defective", "opened"} and re.search(pattern, rest, re.I)]
        facts["item_condition"] = worse[0] if worse else "unused"
    return facts


def show(fact: str, value) -> str:
    return FACT_OPTIONS.get(fact, {}).get(value, str(value))


def clean_form(facts: dict | None) -> dict:
    """Drop empty fields and reject impossible values, so bad input can never satisfy a rule."""
    out = {}
    for k, v in (facts or {}).items():
        if v is None or v == "":
            continue
        if k not in FACT_LABEL:
            raise ValueError("Unknown fact")
        if k in FACT_OPTIONS:
            if v not in FACT_OPTIONS[k]:
                raise ValueError("Unknown option")
        elif type(v) is not int or not 0 <= v <= 3650:
            raise ValueError("Days must be a whole number from 0 to 3650")
        out[k] = v
    return out


def _state(c: dict, form: dict, asked: dict) -> tuple[str, object]:
    f = c["fact"]
    if f in form and f in asked and form[f] != asked[f]:
        return "conflict", f"form: {show(f, form[f])}; question: {show(f, asked[f])}"
    value = form.get(f, asked.get(f))
    if value is None:
        return "missing", None
    if c["op"] == "<=":
        ok = value <= c["value"]
    elif c["op"] == "in":
        ok = value in c["value"]
    else:
        ok = value not in c["value"]
        # "a laptop" in the text does not tell us whether it was final sale: only the form can confirm it.
        if ok and f == "item_type" and f not in form and value in {"electronics", "large_appliance"}:
            return "missing", None
    return ("ok" if ok else "failed"), value


def find_decision(policy: dict, question: str, form: dict, asked: dict) -> dict | None:
    """The decision this question asks for, or None when it only asks what the policy says."""
    for d in policy.get("decisions", []):
        if not re.search(d["intent"], question, re.I):
            continue
        relevant = {c["fact"] for c in d["conditions"]}
        # naming a product ("the warranty for electronics") does not make a question about one customer's case
        has_fact = bool(relevant & (set(form) | (set(asked) - {"item_type"})))
        if has_fact or (CASE.search(question) and not INFO.search(question)):
            return d
    return None


def case_policies(policies: dict[str, dict], question: str, form: dict | None = None) -> list[str]:
    """IDs of the policies whose conditions apply to the case described in the question."""
    form, asked = clean_form(form), extract_facts(question)
    return [pid for pid, p in policies.items() if find_decision(p, question, form, asked)]


def check_policy(policy: dict, question: str, form: dict | None = None) -> PolicyOutcome | None:
    form, asked = clean_form(form), extract_facts(question)
    d = find_decision(policy, question, form, asked)
    if d:
        checks = []
        for c in d["conditions"]:
            state, value = _state(c, form, asked)
            shown = value if state == "conflict" else (None if value is None else show(c["fact"], value))
            checks.append({"text": c["text"], "fact": c["fact"], "value": shown, "state": state})
        pid = policy["kb_id"]
        bad = [c for c in checks if c["state"] in {"failed", "conflict"}]
        missing = [c for c in checks if c["state"] == "missing"]
        if bad:
            why = "; ".join(f"{c['text']} ({FACT_LABEL[c['fact']].lower()}: {c['value']})" for c in bad)
            return PolicyOutcome("decision", d["action"], checks,
                                 f"{pid} does not clearly allow this {d['action']}. A person must decide. Not met: {why}.")
        if missing:
            need = ", ".join(FACT_LABEL[c["fact"]].lower() for c in missing)
            return PolicyOutcome("clarify", d["action"], checks,
                                 f"Before a {d['action']} under {pid} can be drafted, please provide: {need}.")
        return PolicyOutcome("eligible", d["action"], checks, f"All {len(checks)} conditions of {pid} are met.")
    return None
