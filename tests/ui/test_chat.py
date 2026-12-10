import asyncio
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import qasync
from PySide6.QtCore import QMetaObject, QObject, Qt, QUrl
from PySide6.QtQml import QQmlApplicationEngine
from pytestqt.qtbot import QtBot

from jarbas.engines.base import Done, EngineQuotaExceeded, TextDelta
from jarbas.engines.fake import FakeEngine
from jarbas.storage.chat_repository import ChatRepository
from jarbas.storage.db import Database
from jarbas.ui.chat import QUOTA_MESSAGE, ChatController

QML_MAIN = Path(__file__).resolve().parents[2] / "src" / "jarbas" / "ui" / "qml" / "Main.qml"


@pytest.fixture
def loop(qapp: Any) -> Iterator[qasync.QEventLoop]:
    loop = qasync.QEventLoop(qapp)
    asyncio.set_event_loop(loop)
    yield loop
    asyncio.set_event_loop(None)
    loop.close()


def _load_screen(controller: ChatController) -> tuple[QQmlApplicationEngine, QObject]:
    qml = QQmlApplicationEngine()
    qml.rootContext().setContextProperty("chat", controller)
    qml.load(QUrl.fromLocalFile(str(QML_MAIN)))
    roots = qml.rootObjects()
    assert roots, "Main.qml não carregou"
    return qml, roots[0]


def _type_and_send(root: QObject, text: str) -> None:
    input_field = root.findChild(QObject, "input")
    send_button = root.findChild(QObject, "sendButton")
    assert input_field is not None and send_button is not None
    input_field.setProperty("text", text)
    QMetaObject.invokeMethod(send_button, "click", Qt.ConnectionType.DirectConnection)


def _run(loop: qasync.QEventLoop, controller: ChatController) -> None:
    assert controller.last_task is not None
    loop.run_until_complete(controller.last_task)


def test_user_types_sends_and_sees_reply(qtbot: QtBot, loop: qasync.QEventLoop, qapp: Any) -> None:
    engine = FakeEngine(script=[[TextDelta("Boa noite, "), TextDelta("senhor."), Done()]])
    controller = ChatController(engine)
    _qml, root = _load_screen(controller)

    _type_and_send(root, "oi")
    _run(loop, controller)

    assert controller.messages == [
        {"role": "user", "content": "oi"},
        {"role": "assistant", "content": "Boa noite, senhor."},
    ]
    assert controller.busy is False
    history = root.findChild(QObject, "history")
    assert history is not None
    qtbot.waitUntil(lambda: history.property("count") == 2, timeout=2000)


def test_quota_error_is_shown_and_chat_stays_usable(loop: qasync.QEventLoop, qapp: Any) -> None:
    engine = FakeEngine(script=[EngineQuotaExceeded("sem cota"), [TextDelta("De volta."), Done()]])
    controller = ChatController(engine)

    loop.run_until_complete(controller.submit("primeira"))
    assert controller.messages[-1]["content"] == QUOTA_MESSAGE
    assert controller.busy is False

    loop.run_until_complete(controller.submit("segunda"))
    assert controller.messages[-1]["content"] == "De volta."


def test_empty_message_is_ignored(loop: qasync.QEventLoop, qapp: Any) -> None:
    engine = FakeEngine()
    controller = ChatController(engine)

    loop.run_until_complete(controller.submit("   "))

    assert controller.messages == []
    assert engine.calls == []


def test_sent_message_and_reply_are_saved_in_database(
    loop: qasync.QEventLoop, qapp: Any, tmp_path: Path
) -> None:
    db = Database(tmp_path / "jarbas.sqlite3")
    conn = db.connect()
    db.upgrade(conn)
    repo = ChatRepository(conn)
    engine = FakeEngine(script=[[TextDelta("Pois não."), Done()]])
    controller = ChatController(engine, repo)

    loop.run_until_complete(controller.submit("olá"))

    assert repo.messages(1) == [("user", "olá"), ("assistant", "Pois não.")]
    conn.close()
