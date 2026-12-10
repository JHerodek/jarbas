"""Posição dos cartões do painel de widgets, em fração da área (0 a 1)."""

import sqlite3

_UP = (
    """
    CREATE TABLE widget_positions (
        widget_id TEXT PRIMARY KEY,
        x REAL NOT NULL,
        y REAL NOT NULL
    )
    """,
)

_DOWN = ("DROP TABLE widget_positions",)


def up(conn: sqlite3.Connection) -> None:
    for statement in _UP:
        conn.execute(statement)


def down(conn: sqlite3.Connection) -> None:
    for statement in _DOWN:
        conn.execute(statement)
