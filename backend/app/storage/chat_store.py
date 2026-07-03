"""SQLite-backed chat session persistence."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import settings
from app.models.schemas import ChatMessage, ChatSession


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _title_from_message(content: str, max_len: int = 32) -> str:
    text = content.strip().replace("\n", " ")
    if not text:
        return "新对话"
    return text[:max_len] + ("…" if len(text) > max_len else "")


class ChatSessionStore:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or settings.db_path

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL DEFAULT '新对话',
                    preset_id TEXT,
                    messages_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_chat_sessions_updated ON chat_sessions(updated_at DESC)"
            )
            conn.commit()

    def list_sessions(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, title, preset_id, created_at, updated_at, messages_json
                FROM chat_sessions
                ORDER BY updated_at DESC
                """
            ).fetchall()
        result = []
        for row in rows:
            messages = json.loads(row["messages_json"])
            result.append(
                {
                    "id": row["id"],
                    "title": row["title"],
                    "preset_id": row["preset_id"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                    "message_count": len(messages),
                }
            )
        return result

    def get_session(self, session_id: str) -> ChatSession | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM chat_sessions WHERE id = ?", (session_id,)
            ).fetchone()
        if not row:
            return None
        messages_raw = json.loads(row["messages_json"])
        messages = [ChatMessage.model_validate(m) for m in messages_raw]
        return ChatSession(
            id=row["id"],
            title=row["title"],
            preset_id=row["preset_id"],
            messages=messages,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def create_session(self, preset_id: str | None = None, title: str = "新对话") -> ChatSession:
        session_id = str(uuid.uuid4())[:12]
        now = _now()
        session = ChatSession(
            id=session_id,
            title=title,
            preset_id=preset_id,
            messages=[],
            created_at=now,
            updated_at=now,
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO chat_sessions (id, title, preset_id, messages_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (session.id, session.title, session.preset_id, "[]", now, now),
            )
            conn.commit()
        return session

    def save_session(self, session: ChatSession) -> ChatSession:
        session.updated_at = _now()
        messages_json = json.dumps([m.model_dump() for m in session.messages], ensure_ascii=False)
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE chat_sessions
                SET title = ?, preset_id = ?, messages_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (session.title, session.preset_id, messages_json, session.updated_at, session.id),
            )
            conn.commit()
        return session

    def update_messages(
        self,
        session_id: str,
        messages: list[ChatMessage],
        preset_id: str | None = None,
    ) -> ChatSession | None:
        session = self.get_session(session_id)
        if not session:
            return None

        session.messages = messages
        if preset_id is not None:
            session.preset_id = preset_id

        if session.title == "新对话" and messages:
            first_user = next((m for m in messages if m.role == "user"), None)
            if first_user:
                session.title = _title_from_message(first_user.content)

        return self.save_session(session)

    def delete_session(self, session_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM chat_sessions WHERE id = ?", (session_id,))
            conn.commit()
            return cur.rowcount > 0

    def rename_session(self, session_id: str, title: str) -> ChatSession | None:
        session = self.get_session(session_id)
        if not session:
            return None
        session.title = title.strip() or "新对话"
        return self.save_session(session)


chat_store = ChatSessionStore()
