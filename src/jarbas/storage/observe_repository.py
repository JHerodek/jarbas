"""Sessões e eventos de observação no SQLite local (tabelas `observe_*`, migração 0006)."""

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class StoredEvent:
    """Evento gravado, como sai do banco. `detail` é o JSON já convertido."""

    source: str
    kind: str
    occurred_at: datetime
    duration_s: float | None
    detail: dict[str, Any]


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

    def events(self, since: datetime | None = None) -> list[StoredEvent]:
        """Eventos em ordem de horário, a partir de `since` (todos, se for None)."""
        if since is None:
            rows = self._conn.execute(
                "SELECT source, kind, occurred_at, duration_s, detail FROM observe_events "
                "ORDER BY occurred_at, id"
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT source, kind, occurred_at, duration_s, detail FROM observe_events "
                "WHERE occurred_at >= ? ORDER BY occurred_at, id",
                (since.isoformat(),),
            ).fetchall()
        return [
            StoredEvent(
                source=str(source),
                kind=str(kind),
                occurred_at=datetime.fromisoformat(str(occurred)),
                duration_s=None if duration is None else float(duration),
                detail=json.loads(str(detail)),
            )
            for source, kind, occurred, duration, detail in rows
        ]

    def count_events(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM observe_events").fetchone()
        return int(row[0])

    def clear_all(self) -> None:
        """Apaga eventos, resumos e sessões (botão "apagar tudo")."""
        self._conn.execute("DELETE FROM observe_summaries")
        self._conn.execute("DELETE FROM observe_events")
        self._conn.execute("DELETE FROM observe_sessions")
