"""Histórico do chat no SQLite local."""

import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class ConversationSummary:
    """Uma conversa na lista da barra lateral: id, título e data da última mensagem."""

    id: int
    title: str
    updated_at: str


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

    def conversations(self, limit: int = 50) -> list[ConversationSummary]:
        """Conversas mais recentes primeiro (pela última mensagem, ou pela criação)."""
        rows = self._conn.execute(
            """
            SELECT c.id, c.title, COALESCE(MAX(m.created_at), c.created_at) AS updated
            FROM conversations c
            LEFT JOIN messages m ON m.conversation_id = c.id
            GROUP BY c.id
            ORDER BY updated DESC, c.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [ConversationSummary(int(i), str(t), str(u)) for i, t, u in rows]

    def delete_conversation(self, conversation_id: int) -> None:
        """Apaga a conversa e as mensagens dela (sem depender do ON DELETE CASCADE)."""
        self._conn.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
        self._conn.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
