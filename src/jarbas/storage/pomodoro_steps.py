"""Histórico do pomodoro: etapas concluídas, guardadas no SQLite local."""

import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class StepRecord:
    kind: str
    duration_seconds: int
    ended_at: str  # ISO 8601 em UTC


class PomodoroStepRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, kind: str, duration_seconds: int, ended_at: str) -> None:
        self._conn.execute(
            "INSERT INTO pomodoro_steps (kind, duration_seconds, ended_at) VALUES (?, ?, ?)",
            (kind, duration_seconds, ended_at),
        )

    def list(self) -> list[StepRecord]:
        rows = self._conn.execute(
            "SELECT kind, duration_seconds, ended_at FROM pomodoro_steps ORDER BY id"
        ).fetchall()
        return [StepRecord(str(k), int(d), str(e)) for k, d, e in rows]
