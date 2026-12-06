"""SQLite store: every question, its answer, and the human review queue."""
from __future__ import annotations
import os, re, sqlite3, time
from pathlib import Path

DB_PATH = os.environ.get("KB_DB", str(Path(__file__).resolve().parent.parent / "data" / "app.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS queries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at REAL NOT NULL,
  question TEXT NOT NULL,
  norm TEXT NOT NULL,
  answered INTEGER NOT NULL,
  answer TEXT NOT NULL,
  confidence REAL NOT NULL,
  top_source TEXT,
  reason TEXT NOT NULL,            -- ok | needs_review | low_coverage | thumbs_down | curated
  helpful INTEGER,                 -- 1 / 0 / NULL (user feedback)
  review_status TEXT NOT NULL DEFAULT 'none',   -- none | pending | approved | corrected | rejected
  reviewer_answer TEXT,
  reviewer_note TEXT,
  reviewed_at REAL
);
CREATE INDEX IF NOT EXISTS idx_queries_review ON queries(review_status);
CREATE INDEX IF NOT EXISTS idx_queries_norm ON queries(norm);
"""


def norm(q: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", "", q.lower()).strip()


class Store:
    def __init__(self, path: str | None = None):
        self.path = path or DB_PATH
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def log(self, question, answered, answer, confidence, top_source, reason, review_status="none") -> int:
        cur = self.db.execute(
            "INSERT INTO queries(created_at,question,norm,answered,answer,confidence,top_source,reason,review_status)"
            " VALUES(?,?,?,?,?,?,?,?,?)",
            (time.time(), question, norm(question), int(answered), answer, confidence, top_source, reason, review_status))
        self.db.commit()
        return cur.lastrowid

    def curated(self, question: str):
        """A human-approved or corrected answer for this exact question, if one exists."""
        return self.db.execute(
            "SELECT * FROM queries WHERE norm=? AND review_status IN ('approved','corrected') ORDER BY reviewed_at DESC LIMIT 1",
            (norm(question),)).fetchone()

    def get(self, qid: int):
        return self.db.execute("SELECT * FROM queries WHERE id=?", (qid,)).fetchone()

    def feedback(self, qid: int, helpful: bool) -> bool:
        row = self.get(qid)
        if not row:
            return False
        status = row["review_status"]
        reason = row["reason"]
        if not helpful and status == "none":
            status, reason = "pending", "thumbs_down"
        self.db.execute("UPDATE queries SET helpful=?, review_status=?, reason=? WHERE id=?",
                        (int(helpful), status, reason, qid))
        self.db.commit()
        return True

    def queue(self, status: str = "pending"):
        return self.db.execute(
            "SELECT * FROM queries WHERE review_status=? ORDER BY created_at DESC", (status,)).fetchall()

    def resolve(self, qid: int, action: str, answer: str | None, note: str | None):
        status = {"approve": "approved", "correct": "corrected", "reject": "rejected"}[action]
        self.db.execute(
            "UPDATE queries SET review_status=?, reviewer_answer=?, reviewer_note=?, reviewed_at=? WHERE id=?",
            (status, answer, note, time.time(), qid))
        self.db.commit()
        return self.get(qid)

    def stats(self) -> dict:
        q = lambda sql: self.db.execute(sql).fetchone()[0]
        total = q("SELECT COUNT(*) FROM queries")
        return {
            "total": total,
            "answered": q("SELECT COUNT(*) FROM queries WHERE answered=1"),
            "refused": q("SELECT COUNT(*) FROM queries WHERE answered=0"),
            "pending_review": q("SELECT COUNT(*) FROM queries WHERE review_status='pending'"),
            "reviewed": q("SELECT COUNT(*) FROM queries WHERE review_status IN ('approved','corrected','rejected')"),
            "helpful": q("SELECT COUNT(*) FROM queries WHERE helpful=1"),
            "not_helpful": q("SELECT COUNT(*) FROM queries WHERE helpful=0"),
            "avg_confidence": round(q("SELECT COALESCE(AVG(confidence),0) FROM queries"), 3),
        }
