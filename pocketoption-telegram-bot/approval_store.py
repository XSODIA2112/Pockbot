"""Persistent, user-bound manual trade approval records. Never sends broker orders."""
from __future__ import annotations
import os
import sqlite3
import time
import uuid

def _connect():
    path = os.getenv("APPROVAL_DB_PATH", "pockbot_approvals.sqlite3")
    db = sqlite3.connect(path)
    db.execute("""CREATE TABLE IF NOT EXISTS approvals (
        id TEXT PRIMARY KEY, user_id INTEGER NOT NULL, chat_id INTEGER NOT NULL,
        symbol TEXT NOT NULL, direction TEXT NOT NULL, price REAL NOT NULL,
        score INTEGER NOT NULL, status TEXT NOT NULL, created_at INTEGER NOT NULL,
        expires_at INTEGER NOT NULL, resolved_at INTEGER
    )""")
    return db

def create_pending(user_id: int, chat_id: int, symbol: str, direction: str,
                   price: float, score: int, ttl_seconds: int = 90) -> str:
    now = int(time.time())
    approval_id = uuid.uuid4().hex[:16]
    with _connect() as db:
        db.execute("""INSERT INTO approvals
            (id,user_id,chat_id,symbol,direction,price,score,status,created_at,expires_at)
            VALUES (?,?,?,?,?,?,?,'pending',?,?)""",
            (approval_id,user_id,chat_id,symbol,direction,price,score,now,now+ttl_seconds))
    return approval_id

def resolve(approval_id: str, user_id: int, decision: str) -> str:
    if decision not in {"approved_manual", "cancelled"}:
        raise ValueError("Invalid approval decision")
    now = int(time.time())
    with _connect() as db:
        row = db.execute("SELECT user_id,status,expires_at FROM approvals WHERE id=?",
                         (approval_id,)).fetchone()
        if row is None or row[0] != user_id:
            return "unavailable"
        if row[1] != "pending":
            return "already_resolved"
        if row[2] < now:
            db.execute("UPDATE approvals SET status='expired',resolved_at=? WHERE id=?",
                       (now,approval_id))
            return "expired"
        db.execute("UPDATE approvals SET status=?,resolved_at=? WHERE id=? AND status='pending'",
                   (decision,now,approval_id))
    return decision
