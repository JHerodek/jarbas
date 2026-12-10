"""Sessões e eventos de observação no SQLite local (tabelas `observe_*`, migração 0006)."""

import json
import sqlite3
from typing import Any


class ObserveRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def close_open_sessions(self, ended_at: str) -> None:
        """Fecha sessões que ficaram abertas (ex.: o app fechou com a observação ligada)."""
        self._conn.execute(
            "UPDATE observe_sessions SET ended_at = ? WHERE ended_at IS NULL", (ended_at,)
        )

    def open_session(self, started_at: str, sources: list[str]) -> int:
        cursor = self._conn.execute(
            "INSERT INTO observe_sessions (started_at, sources) VALUES (?, ?)",
            (started_at, json.dumps(sources)),
        )
        return int(cursor.lastrowid or 0)

    def close_session(self, session_id: int, ended_at: str) -> None:
        self._conn.execute(
            "UPDATE observe_sessions SET ended_at = ? WHERE id = ? AND ended_at IS NULL",
            (ended_at, session_id),
        )

    def active_session(self) -> tuple[int, str] | None:
        """Sessão aberta, como (id, início), ou None."""
        row = self._conn.execute(
            "SELECT id, started_at FROM observe_sessions WHERE ended_at IS NULL "
            "ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return None if row is None else (int(row[0]), str(row[1]))

    def add_event(
        self,
        session_id: int,
        source: str,
        kind: str,
        occurred_at: str,
        duration_s: float | None,
        detail: dict[str, Any],
    ) -> None:
        self._conn.execute(
            "INSERT INTO observe_events "
            "(session_id, source, kind, occurred_at, duration_s, detail) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (session_id, source, kind, occurred_at, duration_s, json.dumps(detail)),
        )

    def count_events(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM observe_events").fetchone()
        return int(row[0])

    def clear_all(self) -> None:
        """Apaga eventos, resumos e sessões (botão "apagar tudo")."""
        self._conn.execute("DELETE FROM observe_summaries")
        self._conn.execute("DELETE FROM observe_events")
        self._conn.execute("DELETE FROM observe_sessions")
