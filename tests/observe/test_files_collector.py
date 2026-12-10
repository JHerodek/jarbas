import sqlite3
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from jarbas.observe.collectors.files import FilesCollector, FolderOutsideAllowedError
from jarbas.observe.session import ObservationSession
from jarbas.storage.db import Database
from jarbas.storage.observe_repository import ObserveRepository


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    db = Database(tmp_path / "dados" / "jarbas.sqlite3")
    connection = db.connect()
    db.upgrade(connection)
    yield connection
    connection.close()


def _wait_until(condition: Callable[[], bool], timeout: float = 5.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return
        time.sleep(0.05)
    raise AssertionError("o watchdog não entregou o evento a tempo")


def _rows(conn: sqlite3.Connection) -> list[tuple[str, str]]:
    rows = conn.execute("SELECT source, detail FROM observe_events ORDER BY id").fetchall()
    return [(str(s), str(d)) for s, d in rows]


# AC005: pasta em tmp_path registra criação, movimentação e abertura.
def test_creation_and_move_in_watched_folder_are_recorded(
    tmp_path: Path, conn: sqlite3.Connection
) -> None:
    watched = tmp_path / "trabalho"
    watched.mkdir()
    session = ObservationSession(ObserveRepository(conn))
    session.start(frozenset({"arquivos"}))
    collector = FilesCollector(session, [watched], allowed_folders=[tmp_path])
    collector.start_watching()
    try:
        note = watched / "relatorio.txt"
        note.write_text("oi", encoding="utf-8")
        _wait_until(lambda: _pending_count(collector) >= 1)
        note.rename(watched / "relatorio-final.txt")
        _wait_until(lambda: _pending_count(collector) >= 2)
        recorded = _drain_until(collector, 2)
    finally:
        collector.stop_watching()

    assert recorded >= 2
    details = [d for _, d in _rows(conn)]
    assert any('"operacao": "criado"' in d and '"extensao": ".txt"' in d for d in details)
    assert any('"operacao": "movido"' in d for d in details)


def test_details_never_hold_full_path_or_file_name(
    tmp_path: Path, conn: sqlite3.Connection
) -> None:
    watched = tmp_path / "trabalho"
    watched.mkdir()
    session = ObservationSession(ObserveRepository(conn))
    session.start(frozenset({"arquivos"}))
    collector = FilesCollector(session, [watched], allowed_folders=[tmp_path])
    collector.start_watching()
    try:
        (watched / "salario-2026.txt").write_text("x", encoding="utf-8")
        _drain_until(collector, 1)
    finally:
        collector.stop_watching()

    for _, detail in _rows(conn):
        assert str(tmp_path) not in detail
        assert "salario" not in detail


def test_folder_outside_watched_list_is_not_recorded(
    tmp_path: Path, conn: sqlite3.Connection
) -> None:
    watched = tmp_path / "trabalho"
    other = tmp_path / "outra"
    watched.mkdir()
    other.mkdir()
    session = ObservationSession(ObserveRepository(conn))
    session.start(frozenset({"arquivos"}))
    collector = FilesCollector(session, [watched], allowed_folders=[tmp_path])
    collector.start_watching()
    try:
        (other / "fora.txt").write_text("x", encoding="utf-8")
        time.sleep(0.5)
        assert collector.drain() == 0
    finally:
        collector.stop_watching()

    assert _rows(conn) == []


def test_nothing_is_recorded_while_session_is_off(tmp_path: Path, conn: sqlite3.Connection) -> None:
    watched = tmp_path / "trabalho"
    watched.mkdir()
    session = ObservationSession(ObserveRepository(conn))
    collector = FilesCollector(session, [watched], allowed_folders=[tmp_path])
    collector.start_watching()
    try:
        (watched / "nota.md").write_text("x", encoding="utf-8")
        _wait_until(lambda: _pending_count(collector) >= 1)
        assert collector.drain() == 0
    finally:
        collector.stop_watching()

    assert _rows(conn) == []


def test_folder_outside_allowed_list_is_refused(tmp_path: Path, conn: sqlite3.Connection) -> None:
    allowed = tmp_path / "permitida"
    forbidden = tmp_path / "proibida"
    allowed.mkdir()
    forbidden.mkdir()
    session = ObservationSession(ObserveRepository(conn))

    with pytest.raises(FolderOutsideAllowedError):
        FilesCollector(session, [forbidden], allowed_folders=[allowed])


def _pending_count(collector: FilesCollector) -> int:
    return collector._pending.qsize()  # noqa: SLF001 - teste observa a fila interna


def _drain_until(collector: FilesCollector, expected: int) -> int:
    total = 0

    def enough() -> bool:
        nonlocal total
        total += collector.drain()
        return total >= expected

    _wait_until(enough)
    return total
