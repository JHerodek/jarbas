"""Mapeamento de ações: sessões de observação, eventos brutos e resumos (F7-T02).

Tabelas `observe_sessions`, `observe_events` e `observe_summaries`. Os eventos são apagados
pelo botão "apagar tudo", nunca sozinhos (decisão do usuário, em F7-T01).
"""

import sqlite3

_SOURCES = "('historico', 'apps', 'arquivos', 'navegador')"

_UP = (
    """
    CREATE TABLE observe_sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        started_at TEXT NOT NULL,
        ended_at TEXT,
        sources TEXT NOT NULL DEFAULT '[]'
    )
    """,
    f"""
    CREATE TABLE observe_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id INTEGER NOT NULL REFERENCES observe_sessions(id) ON DELETE CASCADE,
        source TEXT NOT NULL CHECK (source IN {_SOURCES}),
        kind TEXT NOT NULL,
        occurred_at TEXT NOT NULL,
        duration_s REAL,
        detail TEXT NOT NULL DEFAULT '{{}}'
    )
    """,
    "CREATE INDEX observe_events_session ON observe_events(session_id, id)",
    """
    CREATE TABLE observe_summaries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        period_start TEXT NOT NULL,
        period_end TEXT NOT NULL,
        summary TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
)

_DOWN = (
    "DROP TABLE observe_summaries",
    "DROP INDEX observe_events_session",
    "DROP TABLE observe_events",
    "DROP TABLE observe_sessions",
)


def up(conn: sqlite3.Connection) -> None:
    for statement in _UP:
        conn.execute(statement)


def down(conn: sqlite3.Connection) -> None:
    for statement in _DOWN:
        conn.execute(statement)
