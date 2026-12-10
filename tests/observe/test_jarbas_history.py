import sqlite3
from pathlib import Path

import pytest

from jarbas.observe.collectors.jarbas_history import JarbasHistoryCollector
from jarbas.observe.session import ObservationSession
from jarbas.storage.db import Database
from jarbas.storage.observe_repository import ObserveRepository
from jarbas.tools.registry import ToolError, ToolRegistry


@pytest.fixture
def conn(tmp_path: Path) -> sqlite3.Connection:
    db = Database(tmp_path / "jarbas.sqlite3")
    connection = db.connect()
    db.upgrade(connection)
    yield connection
    connection.close()


def _rows(conn: sqlite3.Connection) -> list[tuple[str, str, str]]:
    rows = conn.execute("SELECT source, kind, detail FROM observe_events ORDER BY id").fetchall()
    return [(str(s), str(k), str(d)) for s, k, d in rows]


def _wired(conn: sqlite3.Connection) -> tuple[ObservationSession, ToolRegistry]:
    session = ObservationSession(ObserveRepository(conn))
    collector = JarbasHistoryCollector(session)
    registry = ToolRegistry()
    registry.add_listener(collector.record_action)

    @registry.register("Devolve uma saudação.")
    def greet(name: str) -> str:
        return f"Olá, {name}"

    @registry.register("Sempre falha.")
    def broken() -> str:
        raise RuntimeError("falha interna")

    return session, registry


# AC003: comandos e ações executadas viram eventos durante a sessão ligada.
def test_executed_actions_become_events_while_on(conn: sqlite3.Connection) -> None:
    session, registry = _wired(conn)
    session.start(frozenset({"historico"}))

    registry.call("greet", {"name": "João"})

    assert _rows(conn) == [("historico", "acao", '{"nome": "greet", "resultado": "ok"}')]


def test_failed_action_is_recorded_as_falhou(conn: sqlite3.Connection) -> None:
    session, registry = _wired(conn)
    session.start(frozenset({"historico"}))

    with pytest.raises(ToolError, match="erro ao executar broken"):
        registry.call("broken", {})

    assert _rows(conn) == [("historico", "acao", '{"nome": "broken", "resultado": "falhou"}')]


def test_arguments_are_never_stored(conn: sqlite3.Connection) -> None:
    session, registry = _wired(conn)
    session.start(frozenset({"historico"}))

    registry.call("greet", {"name": "segredo-do-usuario"})

    assert "segredo-do-usuario" not in _rows(conn)[0][2]


def test_actions_are_not_recorded_while_off(conn: sqlite3.Connection) -> None:
    _session, registry = _wired(conn)

    registry.call("greet", {"name": "João"})

    assert _rows(conn) == []


def test_refused_call_is_not_recorded(conn: sqlite3.Connection) -> None:
    session, registry = _wired(conn)
    session.start(frozenset({"historico"}))

    with pytest.raises(ToolError):
        registry.call("greet", {"nome_errado": "x"})
    with pytest.raises(ToolError):
        registry.call("nao_existe", {})

    assert _rows(conn) == []


def test_message_is_recorded_without_its_text(conn: sqlite3.Connection) -> None:
    session = ObservationSession(ObserveRepository(conn))
    collector = JarbasHistoryCollector(session)
    session.start(frozenset({"historico"}))

    collector.record_message()

    assert _rows(conn) == [("historico", "mensagem", "{}")]
