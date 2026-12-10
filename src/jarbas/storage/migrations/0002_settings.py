"""Configurações que não cabem no config.toml: hoje, a chave da API do Gemini."""

import sqlite3

_UP = (
    """
    CREATE TABLE settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    )
    """,
)

_DOWN = ("DROP TABLE settings",)


def up(conn: sqlite3.Connection) -> None:
    for statement in _UP:
        conn.execute(statement)


def down(conn: sqlite3.Connection) -> None:
    for statement in _DOWN:
        conn.execute(statement)
