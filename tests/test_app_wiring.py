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


# ---- Controle do PC (F8, AC014): mesmas ferramentas para os três motores ----

DESKTOP_TOOLS = {
    "open_path", "find_documents", "open_website", "media_play_pause", "close_browser",
    "type_text", "press_keys", "mouse_click", "mouse_scroll", "click_element",
    "office_online_find", "send_email", "teams_call", "teams_hang_up",
    "whatsapp_send", "whatsapp_answer", "summarize_email", "summarize_teams",
}  # fmt: skip


class _MarcasDict:
    def __init__(self) -> None:
        self.dados: dict[str, str] = {}

    def get(self, key: str) -> str | None:
        return self.dados.get(key)

    def set(self, key: str, value: str) -> None:
        self.dados[key] = value


def test_controle_do_pc_vem_desligado_por_padrao(tmp_path: Path) -> None:
    from jarbas.app import build_registry

    config = Config(allowed_folders=[str(tmp_path)])
    assert config.desktop_control_enabled is False

    names = {spec.name for spec in build_registry(config).specs()}
    assert DESKTOP_TOOLS.isdisjoint(names)


def test_controle_do_pc_registra_as_ferramentas_para_todos_os_motores(tmp_path: Path) -> None:
    from datetime import UTC, datetime

    from jarbas.app import build_registry
    from jarbas.tools.desktop import build_desktop_tools

    config = Config(allowed_folders=[str(tmp_path)], desktop_control_enabled=True)
    registry = build_registry(config)
    build_desktop_tools(
        registry,
        [tmp_path],
        config.site_aliases,
        marks=_MarcasDict(),
        clock=lambda: datetime.now(UTC),
        engine_name=lambda: "claude",
    )

    names = {spec.name for spec in registry.specs()}
    assert names >= DESKTOP_TOOLS
    # Os três motores recebem o mesmo registro, portanto o mesmo esquema.
    engine = build_engine(config, "persona", None, registry)
    assert isinstance(engine, EngineRouter)
    assert isinstance(engine.primary, ClaudeEngine)


def test_claude_desligado_com_modo_claude_abre_no_automatico(tmp_path: Path) -> None:
    config = Config(allowed_folders=[str(tmp_path)], engine="claude", claude_enabled=False)

    engine = build_engine(config, "persona", None)

    assert engine.mode == "auto"
    assert engine.claude_enabled is False
    assert engine.first_choice() is engine.fallback


def test_ferramentas_de_busca_vem_ligadas_e_terminal_desligado(tmp_path: Path) -> None:
    from jarbas.app import build_registry

    config = Config(allowed_folders=[str(tmp_path)])
    names = {spec.name for spec in build_registry(config).specs()}
    assert {"find_files", "search_text", "edit_file"} <= names
    assert "run_powershell" not in names

    config = Config(allowed_folders=[str(tmp_path)], shell_enabled=True)
    assert "run_powershell" in {spec.name for spec in build_registry(config).specs()}


def test_motor_local_e_o_foundry_com_o_modelo_da_configuracao(tmp_path: Path) -> None:
    from jarbas.engines.local import LocalEngine

    config = Config(allowed_folders=[str(tmp_path)], local_model="phi-4-mini")
    engine = build_engine(config, "persona", None)
    assert isinstance(engine.local, LocalEngine)
    assert engine.local.model == "phi-4-mini"
    assert engine.local.url == ""
