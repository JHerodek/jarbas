import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from jarbas.observe.collectors.windows_activity import (
    WindowActivityCollector,
    WindowSample,
    WindowsForegroundSource,
)
from jarbas.observe.session import ObservationSession
from jarbas.storage.db import Database
from jarbas.storage.observe_repository import ObserveRepository

NOTEPAD = WindowSample(process="notepad.exe", title="Sem título - Bloco de Notas")
BROWSER = WindowSample(process="chrome.exe", title="Documentação - Chrome")


class SimulatedSource:
    """Fonte de janelas roteirizada: cada leitura devolve o próximo item."""

    def __init__(self, script: list[WindowSample | None]) -> None:
        self._script = list(script)

    def sample(self) -> WindowSample | None:
        return self._script.pop(0)


class Ticks:
    """Relógio simulado que avança 5 segundos a cada leitura."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        current = self.now
        self.now += 5.0
        return current


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    db = Database(tmp_path / "jarbas.sqlite3")
    connection = db.connect()
    db.upgrade(connection)
    yield connection
    connection.close()


def _events(conn: sqlite3.Connection) -> list[tuple[str, str, float, str]]:
    rows = conn.execute(
        "SELECT source, detail, duration_s, kind FROM observe_events ORDER BY id"
    ).fetchall()
    return [(str(s), str(d), float(t), str(k)) for s, d, t, k in rows]


# AC004: janela simulada gera evento com processo e duração; título só no banco local.
def test_window_changes_become_events_with_process_and_duration(conn: sqlite3.Connection) -> None:
    session = ObservationSession(ObserveRepository(conn))
    session.start(frozenset({"apps"}))
    source = SimulatedSource([NOTEPAD, NOTEPAD, BROWSER, None, NOTEPAD])
    collector = WindowActivityCollector(session, source, clock=Ticks())

    for _ in range(5):
        collector.sample()
    collector.finish()

    events = _events(conn)
    assert [e[3] for e in events] == ["janela", "janela", "janela"]
    assert [e[2] for e in events] == [10.0, 5.0, 5.0]
    assert '"processo": "notepad.exe"' in events[0][1]
    assert '"processo": "chrome.exe"' in events[1][1]
    assert "Bloco de Notas" in events[0][1]  # título fica guardado localmente


def test_nothing_is_recorded_while_observation_is_off(conn: sqlite3.Connection) -> None:
    session = ObservationSession(ObserveRepository(conn))
    collector = WindowActivityCollector(session, SimulatedSource([NOTEPAD, BROWSER]), Ticks())

    collector.sample()
    collector.sample()
    collector.finish()

    assert _events(conn) == []


def test_same_window_is_one_segment(conn: sqlite3.Connection) -> None:
    session = ObservationSession(ObserveRepository(conn))
    session.start(frozenset({"apps"}))
    collector = WindowActivityCollector(
        session, SimulatedSource([NOTEPAD, NOTEPAD, NOTEPAD]), Ticks()
    )

    for _ in range(3):
        collector.sample()
    collector.finish()

    assert [e[2] for e in _events(conn)] == [15.0]


@pytest.mark.windows
def test_real_foreground_window_has_process_name_or_nothing() -> None:
    sample = WindowsForegroundSource().sample()

    assert sample is None or sample.process.endswith(".exe") or sample.process == ""
