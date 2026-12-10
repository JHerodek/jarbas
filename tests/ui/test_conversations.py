"""Histórico de conversas na barra lateral, nova conversa, apagar e parar a resposta.

Motor falso e banco em `tmp_path`: nada vai à rede nem ao diretório de dados real.
"""

import asyncio
from collections.abc import AsyncIterator, Iterator, Sequence
from pathlib import Path
from typing import Any

import pytest
import qasync
from PySide6.QtCore import QObject, QUrl
from PySide6.QtQml import QQmlApplicationEngine
from pytestqt.qtbot import QtBot

from jarbas.engines.base import Done, EngineEvent, Message, TextDelta, ToolSpec
from jarbas.engines.fake import FakeEngine
from jarbas.storage.chat_repository import ChatRepository
from jarbas.storage.db import Database
from jarbas.ui.chat import STOPPED_EMPTY, STOPPED_NOTICE, ChatController

QML_MAIN = Path(__file__).resolve().parents[2] / "src" / "jarbas" / "ui" / "qml" / "Main.qml"


@pytest.fixture
def loop(qapp: Any) -> Iterator[qasync.QEventLoop]:
    loop = qasync.QEventLoop(qapp)
    asyncio.set_event_loop(loop)
    yield loop
    asyncio.set_event_loop(None)
    loop.close()


@pytest.fixture
def repo(tmp_path: Path) -> Iterator[ChatRepository]:
    db = Database(tmp_path / "jarbas.sqlite3")
    conn = db.connect()
    db.upgrade(conn)
    yield ChatRepository(conn)
    conn.close()


class SlowEngine:
    """Manda um trecho (ou nenhum) e fica esperando até ser cancelado."""

    name = "slow"

    def __init__(self, first: str = "") -> None:
        self.first = first

    async def reply(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> AsyncIterator[EngineEvent]:
        if self.first:
            yield TextDelta(self.first)
        await asyncio.sleep(3600)
        yield Done()


def test_repository_lists_newest_first_and_deletes(repo: ChatRepository) -> None:
    first = repo.create_conversation("primeira")
    repo.add_message(first, "user", "oi")
    second = repo.create_conversation("segunda")
    repo.add_message(second, "user", "olá")

    assert [c.title for c in repo.conversations()] == ["segunda", "primeira"]

    repo.delete_conversation(second)

    assert [c.id for c in repo.conversations()] == [first]
    assert repo.messages(second) == []


def test_first_message_creates_conversation_in_the_list(
    loop: qasync.QEventLoop, repo: ChatRepository
) -> None:
    engine = FakeEngine(script=[[TextDelta("Pois não."), Done()]])
    controller = ChatController(engine, repo)
    assert controller.conversations == []

    loop.run_until_complete(controller.submit("  Que   horas são?  "))

    assert [c["title"] for c in controller.conversations] == ["Que horas são?"]
    assert controller.conversationId == controller.conversations[0]["id"]
    assert controller.conversationTitle == "Que horas são?"


def test_new_conversation_clears_screen_and_keeps_history(
    loop: qasync.QEventLoop, repo: ChatRepository
) -> None:
    engine = FakeEngine(script=[[TextDelta("Um."), Done()], [TextDelta("Dois."), Done()]])
    controller = ChatController(engine, repo)
    loop.run_until_complete(controller.submit("primeira"))
    first_id = controller.conversationId

    controller.newConversation()

    assert controller.messages == []
    assert controller.conversationId == 0
    loop.run_until_complete(controller.submit("segunda"))
    assert len(controller.conversations) == 2

    controller.openConversation(first_id)

    assert controller.messages == [
        {"role": "user", "content": "primeira"},
        {"role": "assistant", "content": "Um."},
    ]
    # A conversa reaberta continua recebendo as próximas mensagens.
    assert engine.calls[-1][-1].content == "segunda"


def test_deleting_open_conversation_returns_to_new(
    loop: qasync.QEventLoop, repo: ChatRepository
) -> None:
    controller = ChatController(FakeEngine(script=[[TextDelta("Sim."), Done()]]), repo)
    loop.run_until_complete(controller.submit("apague-me"))

    controller.deleteConversation(controller.conversationId)

    assert controller.conversations == []
    assert controller.messages == []
    assert controller.conversationId == 0


def test_stop_keeps_partial_reply_and_shows_notice(
    loop: qasync.QEventLoop, repo: ChatRepository
) -> None:
    controller = ChatController(SlowEngine(first="Começando"), repo)  # type: ignore[arg-type]
    controller.send("conte uma história")
    loop.run_until_complete(asyncio.sleep(0.05))
    assert controller.busy is True

    controller.stop()
    with pytest.raises(asyncio.CancelledError):
        assert controller.last_task is not None
        loop.run_until_complete(controller.last_task)

    assert controller.busy is False
    assert controller.messages[-1]["content"] == "Começando"
    assert controller.notice == STOPPED_NOTICE
    assert repo.messages(controller.conversationId)[-1] == ("assistant", "Começando")

    controller.dismissNotice()
    assert controller.notice == ""


def test_stop_before_first_chunk_marks_the_reply(loop: qasync.QEventLoop) -> None:
    controller = ChatController(SlowEngine())  # type: ignore[arg-type]
    controller.send("oi")
    loop.run_until_complete(asyncio.sleep(0.05))

    controller.stop()
    with pytest.raises(asyncio.CancelledError):
        assert controller.last_task is not None
        loop.run_until_complete(controller.last_task)

    assert controller.messages[-1]["content"] == STOPPED_EMPTY


def test_new_conversation_is_refused_while_answering(loop: qasync.QEventLoop) -> None:
    controller = ChatController(SlowEngine(first="..."))  # type: ignore[arg-type]
    controller.send("oi")
    loop.run_until_complete(asyncio.sleep(0.05))

    controller.newConversation()

    assert len(controller.messages) == 2
    assert controller.notice != ""
    controller.stop()
    with pytest.raises(asyncio.CancelledError):
        assert controller.last_task is not None
        loop.run_until_complete(controller.last_task)


def test_sidebar_lists_conversations_and_has_navigation(
    qtbot: QtBot, qapp: Any, repo: ChatRepository
) -> None:
    repo.add_message(repo.create_conversation("Relatório semanal"), "user", "oi")
    controller = ChatController(FakeEngine(), repo)
    qml = QQmlApplicationEngine()
    qml.rootContext().setContextProperty("chat", controller)
    qml.load(QUrl.fromLocalFile(str(QML_MAIN)))
    roots = qml.rootObjects()
    assert roots, "Main.qml não carregou"
    root = roots[0]

    for name in ("newChatButton", "widgetsToggle", "settingsButton", "sendButton", "stopButton"):
        assert root.findChild(QObject, name) is not None, name
    conversations = root.findChild(QObject, "conversationList")
    assert conversations is not None
    qtbot.waitUntil(lambda: conversations.property("count") == 1, timeout=2000)
