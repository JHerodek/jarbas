"""Entrada gráfica do Jarbas: janela Qt com o chat, rodando asyncio via qasync."""

import asyncio
import sys
from collections.abc import AsyncIterator, Sequence
from pathlib import Path

import qasync
from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from jarbas.config import ConfigError, ConfigStore
from jarbas.engines.base import (
    Done,
    Engine,
    EngineEvent,
    EngineUnavailable,
    Message,
    ToolSpec,
)
from jarbas.engines.claude import ClaudeEngine
from jarbas.storage.chat_repository import ChatRepository
from jarbas.storage.db import Database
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


class _UnavailableEngine:
    """Motor configurado mas ainda não implementado: avisa no chat em vez de travar."""

    def __init__(self, name: str, reason: str) -> None:
        self.name = name
        self._reason = reason

    async def reply(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
    ) -> AsyncIterator[EngineEvent]:
        raise EngineUnavailable(self._reason)
        yield Done()  # nunca alcançado; torna o método um gerador assíncrono


def load_persona(path: Path = CONTEXT_FILE) -> str:
    """Lê a persona de `specs/context.md`; se o arquivo não existir, usa o padrão."""
    try:
        text = path.read_text(encoding="utf-8").strip()
    except OSError:
        return DEFAULT_PERSONA
    return text or DEFAULT_PERSONA


def build_engine(engine_name: str, persona: str) -> Engine:
    """Escolhe o motor pela configuração. Gemini chega em F3-T05."""
    if engine_name in ("claude", "auto"):
        return ClaudeEngine(system_prompt=persona)
    return _UnavailableEngine(
        engine_name,
        f"O motor {engine_name} ainda não está disponível nesta versão.",
    )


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
    controller = ChatController(
        build_engine(config.engine, load_persona()),
        ChatRepository(conn),
        face_low_power=config.low_power,
    )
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
