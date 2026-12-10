import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from jarbas.observe.session import DEFAULT_SOURCES, ObservationSession, ObserveError
from jarbas.storage.db import Database, discover_migrations
from jarbas.storage.observe_repository import ObserveRepository

OBSERVE_TABLES = {"observe_sessions", "observe_events", "observe_summaries"}


class Clock:
    """Relógio simulado: cada leitura avança um minuto."""

    def __init__(self) -> None:
        self.now = datetime(2026, 12, 10, 8, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        current = self.now
        self.now = current + timedelta(minutes=1)
        return current


@pytest.fixture
def conn(tmp_path: Path) -> sqlite3.Connection:
    db = Database(tmp_path / "jarbas.sqlite3")
    connection = db.connect()
    db.upgrade(connection)
    yield connection
    connection.close()


def _session(conn: sqlite3.Connection, clock: Clock | None = None) -> ObservationSession:
    return ObservationSession(ObserveRepository(conn), clock or Clock())


def _event_count(conn: sqlite3.Connection) -> int:
    return int(conn.execute("SELECT COUNT(*) FROM observe_events").fetchone()[0])


def _tables(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    return {name for (name,) in rows}


# AC002: nenhum coletor grava com a sessão desligada.
def test_recording_is_refused_while_session_is_off(conn: sqlite3.Connection) -> None:
    session = _session(conn)

    assert session.active is False
    assert session.record("historico", "comando", {"nome": "relogio"}) is False
    assert _event_count(conn) == 0


# AC002: desligar para a coleta na hora.
def test_stopping_halts_recording_at_once(conn: sqlite3.Connection) -> None:
    session = _session(conn)
    session.start()
    assert session.record("historico", "comando", {"nome": "hora"}) is True

    assert session.stop() is True

    assert session.record("historico", "comando", {"nome": "hora"}) is False
    assert _event_count(conn) == 1


def test_source_that_is_not_enabled_is_refused(conn: sqlite3.Connection) -> None:
    session = _session(conn)
    session.start(frozenset({"historico"}))

    assert session.record("apps", "janela", {"processo": "notepad"}, 12.0) is False
    assert _event_count(conn) == 0


def test_events_are_stored_with_detail_while_on(conn: sqlite3.Connection) -> None:
    session = _session(conn)
    session.start()

    assert session.record("historico", "acao", {"resultado": "ok", "motor": "claude"}) is True

    row = conn.execute("SELECT source, kind, detail, session_id FROM observe_events").fetchone()
    assert row[0] == "historico"
    assert row[1] == "acao"
    assert '"motor": "claude"' in row[2]
    assert row[3] == 1


def test_start_and_stop_report_whether_they_changed_anything(conn: sqlite3.Connection) -> None:
    session = _session(conn)

    assert session.stop() is False
    assert session.start() is True
    assert session.start() is False
    assert session.sources == DEFAULT_SOURCES


def test_unknown_source_is_rejected(conn: sqlite3.Connection) -> None:
    session = _session(conn)

    with pytest.raises(ObserveError):
        session.start(frozenset({"teclado"}))
    assert session.active is False


# AC001: o indicador acompanha o estado da sessão.
def test_indicator_follows_session_state(conn: sqlite3.Connection) -> None:
    session = _session(conn)
    assert session.indicator() == "Observação desligada"

    session.start()
    assert session.indicator().startswith("Observação ligada desde ")

    session.stop()
    assert session.indicator() == "Observação desligada"


def test_session_always_starts_off_and_closes_leftover_session(
    conn: sqlite3.Connection,
) -> None:
    first = _session(conn)
    first.start()

    restarted = _session(conn)

    assert restarted.active is False
    open_rows = conn.execute(
        "SELECT COUNT(*) FROM observe_sessions WHERE ended_at IS NULL"
    ).fetchone()[0]
    assert open_rows == 0


# AC009: apagar tudo remove eventos, resumos e sessões, e desliga a observação.
def test_clear_all_deletes_everything_and_stops(conn: sqlite3.Connection) -> None:
    session = _session(conn)
    session.start()
    session.record("historico", "comando", {"nome": "hora"})
    conn.execute(
        "INSERT INTO observe_summaries (period_start, period_end, summary) VALUES (?, ?, ?)",
        ("2026-12-01", "2026-12-07", "{}"),
    )

    session.clear_all()

    assert session.active is False
    for table in ("observe_events", "observe_summaries", "observe_sessions"):
        assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0


def test_clear_all_is_safe_when_already_off(conn: sqlite3.Connection) -> None:
    session = _session(conn)

    session.clear_all()

    assert session.active is False


# Migração 0006: sobe e desce num banco em tmp_path.
def test_observe_migration_upgrades_and_downgrades(tmp_path: Path) -> None:
    db = Database(tmp_path / "jarbas.sqlite3")
    conn = db.connect()
    version_with_observe = max(m.version for m in discover_migrations())

    db.upgrade(conn)
    assert _tables(conn) >= OBSERVE_TABLES

    db.downgrade(conn, target=version_with_observe - 1)
    assert not (OBSERVE_TABLES & _tables(conn))

    db.upgrade(conn)
    assert _tables(conn) >= OBSERVE_TABLES
    conn.close()
