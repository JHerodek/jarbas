"""Entrada gráfica do Jarbas: janela Qt com o chat, rodando asyncio via qasync."""

import asyncio
import os
import sys
from pathlib import Path

import qasync
from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from jarbas.config import Config, ConfigError, ConfigStore
from jarbas.engines.claude import ClaudeEngine
from jarbas.engines.gemini import GEMINI_API_KEY_ENV, GeminiEngine
from jarbas.engines.router import EngineRouter
from jarbas.storage.chat_repository import ChatRepository
from jarbas.storage.db import Database
from jarbas.tools.basic import build_basic_tools
from jarbas.tools.files import build_file_tools
from jarbas.tools.registry import ToolRegistry
from jarbas.ui.chat import ChatController

DATABASE_FILENAME = "jarbas.sqlite3"

QML_MAIN = Path(__file__).resolve().parent / "ui" / "qml" / "Main.qml"
# No executável (PyInstaller) os dados ficam em `sys._MEIPASS`; no código-fonte, na raiz.
_RESOURCE_ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
CONTEXT_FILE = _RESOURCE_ROOT / "specs" / "context.md"
DEFAULT_PERSONA = (
    "Você é Jarbas, um mordomo formal que responde em português do Brasil, "
    "com respostas curtas e humor discreto."
)


def load_persona(path: Path = CONTEXT_FILE) -> str:
    """Lê a persona de `specs/context.md`; se o arquivo não existir, usa o padrão."""
    try:
        text = path.read_text(encoding="utf-8").strip()
    except OSError:
        return DEFAULT_PERSONA
    return text or DEFAULT_PERSONA


def build_registry(config: Config) -> ToolRegistry:
    """Registro de ferramentas do Jarbas: arquivos só nas pastas permitidas da configuração."""
    registry = build_basic_tools(ToolRegistry())
    return build_file_tools(registry, _folders(config))


def build_engine(config: Config, persona: str) -> EngineRouter:
    """Roteador com Claude como principal e Gemini como reserva, conforme o modo da configuração.

    A chave do Gemini sai do ambiente do processo: o Bash do Claude herda o ambiente e não
    deve enxergá-la. O Gemini recebe a chave guardada aqui.
    """
    registry = build_registry(config)
    gemini_key = os.environ.pop(GEMINI_API_KEY_ENV, None)
    return EngineRouter(
        primary=ClaudeEngine(system_prompt=persona, registry=registry, folders=_folders(config)),
        fallback=GeminiEngine(system_prompt=persona, registry=registry, api_key=gemini_key),
        mode=config.engine,
    )


def _folders(config: Config) -> list[Path]:
    return [Path(f) for f in config.allowed_folders]


def run() -> int:
    app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    loop = qasync.QEventLoop(app)
    asyncio.set_event_loop(loop)

    try:
        store = ConfigStore()
        config = store.load()
    except ConfigError as exc:
        print(f"Configuração inválida: {exc}", file=sys.stderr)
        return 1

    database = Database(store.data_dir / DATABASE_FILENAME)
    conn = database.connect()
    database.upgrade(conn)

    def save_mode(mode: str) -> None:
        config.engine = mode  # type: ignore[assignment]  # validado pela tela contra ENGINES
        store.save(config)

    engine = build_engine(config, load_persona())
    controller = ChatController(
        engine,
        ChatRepository(conn),
        low_power=config.low_power,
        on_mode_changed=save_mode,
    )
    # Edit, Write e Bash pedem confirmação na tela antes de rodar.
    if isinstance(engine.primary, ClaudeEngine):
        engine.primary.confirm = controller.request_confirmation
    qml = QQmlApplicationEngine()
    qml.rootContext().setContextProperty("chat", controller)
    qml.load(QUrl.fromLocalFile(str(QML_MAIN)))
    if not qml.rootObjects():
        print("Não foi possível carregar a tela do Jarbas.", file=sys.stderr)
        return 1

    app.aboutToQuit.connect(loop.stop)
    with loop:
        loop.run_forever()
    return 0
