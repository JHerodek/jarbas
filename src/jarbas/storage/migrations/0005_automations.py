"""Automações agendadas e o log de cada execução (tabelas `automations` e `automation_runs`)."""

import sqlite3

_UP = (
    """
    CREATE TABLE automations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        steps TEXT NOT NULL,
        schedule TEXT NOT NULL,
        secret_env TEXT NOT NULL DEFAULT '[]',
        approved_definition TEXT,
        active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
        next_run_at TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE automation_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        automation_id INTEGER NOT NULL REFERENCES automations(id) ON DELETE CASCADE,
        started_at TEXT NOT NULL,
        finished_at TEXT,
        status TEXT CHECK (status IN ('ok', 'falhou', 'aguardando aprovação')),
        origin TEXT NOT NULL CHECK (origin IN ('agendada', 'perdida', 'manual')),
        failed_step INTEGER,
        engines TEXT NOT NULL DEFAULT '[]',
        summary TEXT NOT NULL DEFAULT ''
    )
    """,
    "CREATE INDEX automation_runs_automation ON automation_runs(automation_id, id)",
)

_DOWN = (
    "DROP INDEX automation_runs_automation",
    "DROP TABLE automation_runs",
    "DROP TABLE automations",
)


def up(conn: sqlite3.Connection) -> None:
    for statement in _UP:
        conn.execute(statement)


def down(conn: sqlite3.Connection) -> None:
    for statement in _DOWN:
        conn.execute(statement)
