import sqlite3
from pathlib import Path
from typing import Any

from jarbas.app import (
    DESKTOP_TOOL_NAMES,
    build_desktop_tools,
    build_engine,
    build_registry,
    wire_request_hooks,
)
from jarbas.config import Config
from jarbas.engines.claude import ClaudeEngine
from jarbas.engines.gemini import GeminiEngine
from jarbas.engines.router import EngineRouter
from jarbas.storage.db import Database
from jarbas.storage.settings_repository import SettingsRepository
from jarbas.tools.input import InputGuard
from jarbas.tools.registry import ToolRegistry


def test_motor_reserva_recebe_modelo_e_chave(tmp_path: Path) -> None:
    config = Config(allowed_folders=[str(tmp_path)], gemini_model="modelo-de-teste")

    engine = build_engine(config, "persona", "chave-de-teste")

    assert isinstance(engine, EngineRouter)
    assert isinstance(engine.fallback, GeminiEngine)
    assert engine.fallback.model == "modelo-de-teste"
    assert engine.fallback._api_key == "chave-de-teste"


def test_claude_recebe_a_primeira_pasta_permitida(tmp_path: Path) -> None:
    config = Config(allowed_folders=[str(tmp_path)])

    engine = build_engine(config, "persona", None)

    assert isinstance(engine.primary, ClaudeEngine)
    assert engine.primary.folders == (tmp_path.resolve(),)


def test_acao_chamada_em_outra_thread_e_gravada_no_historico(qtbot: object, tmp_path: Path) -> None:
    # Automações e voz chamam o registro por `asyncio.to_thread`; a conexão SQLite é da
    # thread da interface. Sem o despachante, gravar o histórico estourava ProgrammingError.
    import asyncio

    import qasync
    from PySide6.QtWidgets import QApplication

    from jarbas.app import wire_history
    from jarbas.observe.collectors.jarbas_history import JarbasHistoryCollector
    from jarbas.observe.session import ObservationSession
    from jarbas.storage.db import Database
    from jarbas.storage.observe_repository import ObserveRepository
    from jarbas.tools.registry import ToolRegistry
    from jarbas.ui.dispatch import UiDispatcher

    db = Database(tmp_path / "jarbas.sqlite3")
    conn = db.connect()
    db.upgrade(conn)
    session = ObservationSession(ObserveRepository(conn))
    session.start(frozenset({"historico"}))
    registry = ToolRegistry()

    @registry.register("Devolve um texto.")
    def ping() -> str:
        return "pong"

    wire_history(registry, JarbasHistoryCollector(session), UiDispatcher())

    loop = qasync.QEventLoop(QApplication.instance())
    try:
        result = loop.run_until_complete(asyncio.to_thread(registry.call, "ping", {}))
    finally:
        loop.close()

    assert result == "pong"
    rows = conn.execute("SELECT source, kind FROM observe_events").fetchall()
    assert rows == [("historico", "acao")]


def _conn(tmp_path: Path) -> sqlite3.Connection:
    db = Database(tmp_path / "jarbas.sqlite3")
    connection = db.connect()
    db.upgrade(connection)
    return connection


def _direto(fn: Any, *args: Any) -> Any:
    return fn(*args)


def test_controle_do_pc_fica_desligado_por_padrao(tmp_path: Path) -> None:
    config = Config(allowed_folders=[str(tmp_path)])

    registry, marks = build_desktop_tools(
        ToolRegistry(), config, _conn(tmp_path), _direto, lambda: None, InputGuard()
    )

    assert marks is None
    assert not set(DESKTOP_TOOL_NAMES) & {spec.name for spec in registry.specs()}


def test_controle_do_pc_ligado_registra_as_dezoito_ferramentas(tmp_path: Path) -> None:
    config = Config(allowed_folders=[str(tmp_path)], desktop_control_enabled=True)

    registry, marks = build_desktop_tools(
        ToolRegistry(), config, _conn(tmp_path), _direto, lambda: None, InputGuard()
    )

    assert len(DESKTOP_TOOL_NAMES) == 18
    assert set(DESKTOP_TOOL_NAMES) <= {spec.name for spec in registry.specs()}
    assert marks is not None


def test_tres_motores_recebem_o_mesmo_registro_e_as_mesmas_ferramentas(tmp_path: Path) -> None:
    # AC014: Claude, Gemini e Gemma usam o mesmo registro, logo o mesmo esquema.
    config = Config(
        allowed_folders=[str(tmp_path)], desktop_control_enabled=True, gemini_model="modelo"
    )
    registry, _ = build_desktop_tools(
        build_registry(config), config, _conn(tmp_path), _direto, lambda: None, InputGuard()
    )

    engine = build_engine(config, "persona", "chave-de-teste", registry)

    assert engine.primary.registry is registry
    assert engine.fallback is not None and engine.fallback.registry is registry
    assert engine.local is not None and engine.local.registry is registry
    nomes = {spec.name for spec in registry.specs()}
    assert set(DESKTOP_TOOL_NAMES) <= nomes


def test_pedido_novo_limpa_a_rodada_e_a_parada(tmp_path: Path) -> None:
    config = Config(allowed_folders=[str(tmp_path)], desktop_control_enabled=True)
    conn = _conn(tmp_path)
    guard = InputGuard()
    registry, marks = build_desktop_tools(
        ToolRegistry(), config, conn, _direto, lambda: None, guard
    )
    engine = build_engine(config, "persona", None, registry)
    request_start = wire_request_hooks(engine, registry, guard, marks)

    registry.mark_external_content()
    guard.stopped = True
    request_start()

    assert registry.external_content is False
    assert guard.stopped is False


def test_marca_do_resumo_so_grava_quando_a_resposta_termina_bem(tmp_path: Path) -> None:
    config = Config(allowed_folders=[str(tmp_path)], desktop_control_enabled=True)
    conn = _conn(tmp_path)
    registry, marks = build_desktop_tools(
        ToolRegistry(), config, conn, _direto, lambda: None, InputGuard()
    )
    assert marks is not None
    engine = build_engine(config, "persona", None, registry)
    wire_request_hooks(engine, registry, InputGuard(), marks)
    assert engine.on_request_done is not None

    marks.hold("summary_last_email_at", marks.now())
    engine.on_request_done(False)  # resposta falhou: a marca não avança
    assert SettingsRepository(conn).get("summary_last_email_at") is None

    marks.hold("summary_last_email_at", marks.now())
    engine.on_request_done(True)  # resposta entregue: a marca avança
    assert SettingsRepository(conn).get("summary_last_email_at") is not None
