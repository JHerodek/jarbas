"""Histórico de etapas concluídas do pomodoro."""

import sqlite3

_UP = (
    """
    CREATE TABLE pomodoro_steps (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kind TEXT NOT NULL,
        duration_seconds INTEGER NOT NULL,
        ended_at TEXT NOT NULL
    )
    """,
)

_DOWN = ("DROP TABLE pomodoro_steps",)


def up(conn: sqlite3.Connection) -> None:
    for statement in _UP:
        conn.execute(statement)


def down(conn: sqlite3.Connection) -> None:
    for statement in _DOWN:
        conn.execute(statement)
