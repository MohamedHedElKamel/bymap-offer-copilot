"""SQLite history: what the model generated, and what the owner finally approved."""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB = Path(__file__).parent.parent / "data" / "history.db"


def _conn() -> sqlite3.Connection:
    DB.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE IF NOT EXISTS offers (
        id INTEGER PRIMARY KEY, created_at TEXT, shop TEXT, words TEXT,
        generated TEXT, status TEXT DEFAULT 'proposed', approved TEXT, approved_at TEXT)""")
    return conn


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def save_generation(shop: dict, words: str, result: dict) -> int:
    with _conn() as c:
        cur = c.execute("INSERT INTO offers (created_at, shop, words, generated) VALUES (?,?,?,?)",
                        (_now(), json.dumps(shop), words, json.dumps(result, ensure_ascii=False)))
        return cur.lastrowid


def get(offer_id: int) -> dict | None:
    with _conn() as c:
        row = c.execute("SELECT * FROM offers WHERE id=?", (offer_id,)).fetchone()
    return dict(row) if row else None


def approve(offer_id: int, approved: dict) -> None:
    # The generated version is never overwritten: both versions stay on record.
    with _conn() as c:
        c.execute("UPDATE offers SET status='approved', approved=?, approved_at=? WHERE id=?",
                  (json.dumps(approved, ensure_ascii=False), _now(), offer_id))


def history(limit: int = 50) -> list[dict]:
    with _conn() as c:
        rows = c.execute("SELECT id, created_at, words, status FROM offers ORDER BY id DESC LIMIT ?",
                         (limit,)).fetchall()
    return [dict(r) for r in rows]
