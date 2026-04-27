"""
SQLite memory layer — conversations, user settings, reminders.
All operations are async via aiosqlite.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Any

import aiosqlite

DB_PATH = os.getenv("DATABASE_PATH", "data/pocket_ai.db")


def _db() -> aiosqlite.Connection:
    """Return an aiosqlite async context manager for the database."""
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    conn = aiosqlite.connect(DB_PATH)
    return conn


async def init_db() -> None:
    """Create all tables on startup."""
    async with _db() as db:
        db.row_factory = aiosqlite.Row
        await db.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id    INTEGER NOT NULL,
                role       TEXT    NOT NULL,
                content    TEXT    NOT NULL,
                mode       TEXT    DEFAULT 'default',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS user_settings (
                user_id     INTEGER PRIMARY KEY,
                mode        TEXT    DEFAULT 'default',
                language    TEXT    DEFAULT NULL,
                voice_reply BOOLEAN DEFAULT 0,
                facts       TEXT    DEFAULT '[]',
                username    TEXT    DEFAULT NULL,
                first_name  TEXT    DEFAULT NULL,
                updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS reminders (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id    INTEGER NOT NULL,
                chat_id    INTEGER NOT NULL,
                message    TEXT    NOT NULL,
                remind_at  TIMESTAMP NOT NULL,
                sent       BOOLEAN DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute(
            "CREATE INDEX IF NOT EXISTS idx_conv_user ON conversations(user_id, created_at DESC)"
        )
        await db.execute(
            "CREATE INDEX IF NOT EXISTS idx_remind_due ON reminders(remind_at, sent)"
        )
        await db.commit()


# ── Conversation history ──────────────────────────────────────────────────────

async def add_message(user_id: int, role: str, content: str, mode: str = "default") -> None:
    async with _db() as db:
        db.row_factory = aiosqlite.Row
        await db.execute(
            "INSERT INTO conversations (user_id, role, content, mode) VALUES (?, ?, ?, ?)",
            (user_id, role, content, mode),
        )
        await db.commit()


async def get_history(user_id: int, limit: int | None = None) -> list[dict[str, str]]:
    max_msgs = limit or int(os.getenv("MAX_HISTORY", "20"))
    async with _db() as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """
            SELECT role, content FROM (
                SELECT role, content, created_at
                FROM conversations
                WHERE user_id = ?
                ORDER BY created_at DESC
                LIMIT ?
            ) ORDER BY created_at ASC
            """,
            (user_id, max_msgs),
        ) as cursor:
            rows = await cursor.fetchall()
    return [{"role": r["role"], "content": r["content"]} for r in rows]


async def clear_history(user_id: int) -> int:
    async with _db() as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "DELETE FROM conversations WHERE user_id = ?", (user_id,)
        )
        await db.commit()
        return cursor.rowcount


# ── User settings ─────────────────────────────────────────────────────────────

async def get_settings(user_id: int) -> dict[str, Any]:
    async with _db() as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM user_settings WHERE user_id = ?", (user_id,)
        ) as cursor:
            row = await cursor.fetchone()
    if row is None:
        return {
            "user_id": user_id, "mode": "default", "language": None,
            "voice_reply": False, "facts": [], "username": None, "first_name": None,
        }
    d = dict(row)
    d["facts"] = json.loads(d["facts"] or "[]")
    d["voice_reply"] = bool(d["voice_reply"])
    return d


async def upsert_settings(user_id: int, **kwargs: Any) -> None:
    current = await get_settings(user_id)
    current.update(kwargs)
    if isinstance(current["facts"], list):
        current["facts"] = json.dumps(current["facts"])
    async with _db() as db:
        db.row_factory = aiosqlite.Row
        await db.execute(
            """
            INSERT INTO user_settings (user_id, mode, language, voice_reply, facts, username, first_name, updated_at)
            VALUES (:user_id, :mode, :language, :voice_reply, :facts, :username, :first_name, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id) DO UPDATE SET
                mode        = excluded.mode,
                language    = excluded.language,
                voice_reply = excluded.voice_reply,
                facts       = excluded.facts,
                username    = excluded.username,
                first_name  = excluded.first_name,
                updated_at  = excluded.updated_at
            """,
            current,
        )
        await db.commit()


async def add_fact(user_id: int, fact: str) -> None:
    settings = await get_settings(user_id)
    facts: list[str] = settings["facts"]
    if fact not in facts:
        facts.append(fact)
    await upsert_settings(user_id, facts=facts)


async def get_facts(user_id: int) -> list[str]:
    settings = await get_settings(user_id)
    return settings["facts"]


async def clear_facts(user_id: int) -> None:
    await upsert_settings(user_id, facts=[])


# ── Reminders ─────────────────────────────────────────────────────────────────

async def add_reminder(user_id: int, chat_id: int, message: str, remind_at: datetime) -> int:
    async with _db() as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "INSERT INTO reminders (user_id, chat_id, message, remind_at) VALUES (?, ?, ?, ?)",
            (user_id, chat_id, message, remind_at.isoformat()),
        )
        await db.commit()
        return cursor.lastrowid  # type: ignore[return-value]


async def get_due_reminders() -> list[dict[str, Any]]:
    now = datetime.utcnow().isoformat()
    async with _db() as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM reminders WHERE sent = 0 AND remind_at <= ? ORDER BY remind_at",
            (now,),
        ) as cursor:
            rows = await cursor.fetchall()
    return [dict(r) for r in rows]


async def mark_reminder_sent(reminder_id: int) -> None:
    async with _db() as db:
        db.row_factory = aiosqlite.Row
        await db.execute("UPDATE reminders SET sent = 1 WHERE id = ?", (reminder_id,))
        await db.commit()


async def get_user_reminders(user_id: int) -> list[dict[str, Any]]:
    async with _db() as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM reminders WHERE user_id = ? AND sent = 0 ORDER BY remind_at",
            (user_id,),
        ) as cursor:
            rows = await cursor.fetchall()
    return [dict(r) for r in rows]


# ── Rate limiting ─────────────────────────────────────────────────────────────

async def count_recent_messages(user_id: int, window_seconds: int = 3600) -> int:
    """Count messages sent by user in the last `window_seconds`."""
    async with _db() as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """
            SELECT COUNT(*) as cnt FROM conversations
            WHERE user_id = ? AND role = 'user'
            AND created_at >= datetime('now', ? || ' seconds')
            """,
            (user_id, f"-{window_seconds}"),
        ) as cursor:
            row = await cursor.fetchone()
    return row["cnt"] if row else 0


# ── Export ────────────────────────────────────────────────────────────────────

async def get_all_history(user_id: int) -> list[dict[str, Any]]:
    async with _db() as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT role, content, mode, created_at FROM conversations WHERE user_id = ? ORDER BY created_at ASC",
            (user_id,),
        ) as cursor:
            rows = await cursor.fetchall()
    return [dict(r) for r in rows]
