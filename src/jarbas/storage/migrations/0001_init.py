"""Esquema inicial: conversas e mensagens do chat."""

import sqlite3

_UP = (
    """
    CREATE TABLE conversations (
        id INTEGER PRIMARY KEY,
        title TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE messages (
        id INTEGER PRIMARY KEY,
        conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
        role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
        content TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    "CREATE INDEX messages_conversation ON messages(conversation_id, id)",
)

_DOWN = (
    "DROP INDEX messages_conversation",
    "DROP TABLE messages",
    "DROP TABLE conversations",
)


def up(conn: sqlite3.Connection) -> None:
    for statement in _UP:
        conn.execute(statement)


def down(conn: sqlite3.Connection) -> None:
    for statement in _DOWN:
        conn.execute(statement)
