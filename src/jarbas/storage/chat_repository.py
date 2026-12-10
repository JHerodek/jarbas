"""Histórico do chat no SQLite local."""

import sqlite3


class ChatRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def create_conversation(self, title: str) -> int:
        cursor = self._conn.execute("INSERT INTO conversations (title) VALUES (?)", (title,))
        return int(cursor.lastrowid or 0)

    def add_message(self, conversation_id: int, role: str, content: str) -> None:
        self._conn.execute(
            "INSERT INTO messages (conversation_id, role, content) VALUES (?, ?, ?)",
            (conversation_id, role, content),
        )

    def messages(self, conversation_id: int) -> list[tuple[str, str]]:
        rows = self._conn.execute(
            "SELECT role, content FROM messages WHERE conversation_id = ? ORDER BY id",
            (conversation_id,),
        ).fetchall()
        return [(str(role), str(content)) for role, content in rows]
