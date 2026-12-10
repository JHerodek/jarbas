"""Posição de cada cartão do painel, guardada no SQLite local (tabela `widget_positions`)."""

import sqlite3


class WidgetPositionRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def get(self, widget_id: str) -> tuple[float, float] | None:
        row = self._conn.execute(
            "SELECT x, y FROM widget_positions WHERE widget_id = ?", (widget_id,)
        ).fetchone()
        return None if row is None else (float(row[0]), float(row[1]))

    def set(self, widget_id: str, x: float, y: float) -> None:
        self._conn.execute(
            "INSERT INTO widget_positions (widget_id, x, y) VALUES (?, ?, ?) "
            "ON CONFLICT(widget_id) DO UPDATE SET x = excluded.x, y = excluded.y",
            (widget_id, x, y),
        )
