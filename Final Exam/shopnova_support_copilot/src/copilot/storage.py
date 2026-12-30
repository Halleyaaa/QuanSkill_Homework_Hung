"""What the app keeps in the database: policies, tickets, saved notes. Accounts are in accounts.py, the usage log in monitoring.py."""
from __future__ import annotations

import json

from .database import Database, utc_text, utc_time
from .kb_backend import SENT_SPLIT
from .schemas import MemoryRecord

COMPARED = ("kb_id", "title", "version", "category", "rule", "owner", "origin", "last_reviewed", "approved", "body", "exceptions", "decisions")


# ------------------------------------------------------------------ policies
def import_policies(con, rows: list[dict], vi: dict) -> None:
    """Replace all policies with the project files. The caller owns the transaction."""
    con.execute("DELETE FROM Policies")                 # the child tables follow (ON DELETE CASCADE)
    for p in rows:
        pid = p["kb_id"]
        con.execute("INSERT INTO Policies (kb_id, title_en, title_vi, version, category, rule_en, owner, origin, last_reviewed, approved) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?)", (pid, p["title"], vi["titles"][p["title"]], p["version"], p["category"], p["rule"],
                                                     p["owner"], p["origin"], p["last_reviewed"], int(p["approved"])))
        for n, para in enumerate(p["body"].split("\n\n"), start=1):
            for k, s in enumerate(SENT_SPLIT.split(para), start=1):
                con.execute("INSERT INTO PolicySentences VALUES (?,?,?,?,?)", (pid, n, k, s, vi["texts"][s]))
        for n, text in enumerate(p["exceptions"], start=1):
            con.execute("INSERT INTO PolicyExceptions VALUES (?,?,?,?)", (pid, n, text, vi["texts"][text]))
        for n, d in enumerate(p["decisions"], start=1):
            con.execute("INSERT INTO PolicyDecisions VALUES (?,?,?,?,?)", (pid, n, d["action"], vi["actions"][d["action"]], d["intent"]))
            for k, c in enumerate(d["conditions"], start=1):
                con.execute("INSERT INTO PolicyConditions VALUES (?,?,?,?,?,?,?,?)",
                            (pid, n, k, c["fact"], c["op"], json.dumps(c["value"]), c["text"], vi["conditions"][c["text"]]))


def load_policies_from_db(db: Database) -> tuple[list[dict], dict]:
    """The policies in the shape of data/knowledge_articles.jsonl, and the translations in the shape of data/policies_vi.json."""
    with db.transaction() as con:
        def rows(sql):
            cur = con.execute(sql)
            names = [d[0] for d in cur.description]
            return [dict(zip(names, r)) for r in cur.fetchall()]
        heads = rows("SELECT * FROM Policies ORDER BY kb_id")
        sentences = rows("SELECT * FROM PolicySentences ORDER BY kb_id, paragraph_no, sentence_no")
        exceptions = rows("SELECT * FROM PolicyExceptions ORDER BY kb_id, exception_no")
        decisions = rows("SELECT * FROM PolicyDecisions ORDER BY kb_id, decision_no")
        conditions = rows("SELECT * FROM PolicyConditions ORDER BY kb_id, decision_no, condition_no")
    vi = {"titles": {h["title_en"]: h["title_vi"] for h in heads},
          "texts": {r["text_en"]: r["text_vi"] for r in exceptions + sentences},        # a full sentence wins over an exception
          "conditions": {c["text_en"]: c["text_vi"] for c in conditions},
          "actions": {d["action_en"]: d["action_vi"] for d in decisions}}
    policies = []
    for h in heads:
        pid, paragraphs = h["kb_id"], {}
        for s in sentences:
            if s["kb_id"] == pid:
                paragraphs.setdefault(s["paragraph_no"], []).append(s["text_en"])
        policies.append({
            "kb_id": pid, "title": h["title_en"], "version": h["version"], "category": h["category"], "rule": h["rule_en"],
            "owner": h["owner"], "origin": h["origin"], "last_reviewed": str(h["last_reviewed"]), "approved": bool(h["approved"]),
            "body": "\n\n".join(" ".join(p) for p in paragraphs.values()),
            "exceptions": [e["text_en"] for e in exceptions if e["kb_id"] == pid],
            "decisions": [{"action": d["action_en"], "intent": d["intent"], "conditions": [
                {"fact": c["fact"], "op": c["operator"], "text": c["text_en"], "value": json.loads(c["value_json"])}
                for c in conditions if (c["kb_id"], c["decision_no"]) == (pid, d["decision_no"])]}
                for d in decisions if d["kb_id"] == pid]})
    return policies, vi


def differences(db_rows: list[dict], file_rows: list[dict]) -> list[str]:
    """Policy IDs whose text or conditions are not the ones the evaluation was run on."""
    a, b = ({r["kb_id"]: {k: r[k] for k in COMPARED} for r in rows} for rows in (db_rows, file_rows))
    return sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))


# ------------------------------------------------------------------ tickets
def load_tickets(db: Database) -> dict[str, str]:
    return {r["ticket_id"]: r["title"] for r in db.query("SELECT ticket_id, title FROM Tickets ORDER BY ticket_id")}


# ------------------------------------------------------------------ saved notes
class SQLMemoryStore:
    """Same methods as JSONMemoryStore, so the service and the page do not know which one they use."""
    COLUMNS = ("memory_id", "memory_type", "text", "scope_type", "scope_id", "source_turn_ids", "importance", "active",
               "created_at", "updated_at", "expires_at")

    def __init__(self, db: Database):
        self.db = db

    @staticmethod
    def _values(m: MemoryRecord) -> tuple:
        return (m.memory_id, m.memory_type, m.text, m.scope_type, m.scope_id, json.dumps(m.source_turn_ids), m.importance,
                int(m.active), utc_text(m.created_at), utc_text(m.updated_at), utc_text(m.expires_at))

    @staticmethod
    def _record(row: dict) -> MemoryRecord:
        times = {k: utc_time(row[k]) for k in ("created_at", "updated_at", "expires_at")}
        return MemoryRecord(**{**row, **times, "source_turn_ids": json.loads(row["source_turn_ids"]), "active": bool(row["active"])})

    def add(self, memory: MemoryRecord) -> MemoryRecord:
        self.db.run(f"INSERT INTO Notes ({', '.join(self.COLUMNS)}) VALUES ({', '.join('?' * len(self.COLUMNS))})", self._values(memory))
        return memory

    def get(self, memory_id: str) -> MemoryRecord | None:
        rows = self.db.query("SELECT * FROM Notes WHERE memory_id = ?", (memory_id,))
        return self._record(rows[0]) if rows else None

    def list_for_scope(self, scope_type: str, scope_id: str, active_only: bool = True) -> list[MemoryRecord]:
        rows = self.db.query("SELECT * FROM Notes WHERE scope_type = ? AND scope_id = ? ORDER BY created_at", (scope_type, scope_id))
        return [m for m in map(self._record, rows) if m.active or not active_only]

    def update(self, memory: MemoryRecord) -> MemoryRecord:
        values = self._values(memory)
        if not self.db.run(f"UPDATE Notes SET {', '.join(c + ' = ?' for c in self.COLUMNS[1:])} WHERE memory_id = ?", values[1:] + values[:1]):
            raise KeyError(memory.memory_id)
        return memory

    def delete(self, memory_id: str) -> bool:
        return self.db.run("DELETE FROM Notes WHERE memory_id = ?", (memory_id,)) > 0
