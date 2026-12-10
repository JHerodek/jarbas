from pathlib import Path

from jarbas.app import build_engine
from jarbas.config import Config
from jarbas.engines.claude import ClaudeEngine
from jarbas.engines.gemini import GeminiEngine
from jarbas.engines.router import EngineRouter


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
