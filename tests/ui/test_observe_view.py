import asyncio
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import QMetaObject, QObject, Qt, QUrl
from PySide6.QtQml import QQmlApplicationEngine

from jarbas.engines.base import Done, TextDelta
from jarbas.engines.fake import FakeEngine
from jarbas.observe.collectors.jarbas_history import JarbasHistoryCollector
from jarbas.observe.session import ObservationSession
from jarbas.storage.db import Database
from jarbas.storage.observe_repository import ObserveRepository
from jarbas.ui.chat import ChatController
from jarbas.ui.observe_view import ALREADY_ON_REPLY, STARTED_REPLY, ObserveController

QML_MAIN = Path(__file__).resolve().parents[2] / "src" / "jarbas" / "ui" / "qml" / "Main.qml"


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[Any]:
    db = Database(tmp_path / "jarbas.sqlite3")
    connection = db.connect()
    db.upgrade(connection)
    yield connection
    connection.close()


def _controller(conn: Any) -> ObserveController:
    return ObserveController(ObservationSession(ObserveRepository(conn)))


def test_toggle_turns_observation_on_and_off(qapp: Any, conn: Any) -> None:
    controller = _controller(conn)

    controller.toggle()
    assert controller.property("active") is True
    assert str(controller.property("indicator")).startswith("Observação ligada")

    controller.toggle()
    assert controller.property("active") is False
    assert controller.property("indicator") == "Observação desligada"


def test_text_command_starts_and_answers_without_engine(qapp: Any, conn: Any) -> None:
    controller = _controller(conn)

    assert controller.handle_text("observe minha semana") == STARTED_REPLY
    assert controller.handle_text("observe minha semana") == ALREADY_ON_REPLY
    assert controller.property("active") is True


def test_other_text_is_not_handled(qapp: Any, conn: Any) -> None:
    controller = _controller(conn)

    assert controller.handle_text("que horas são") is None
    assert controller.property("active") is False


def test_observe_command_in_chat_never_reaches_engine(qapp: Any, conn: Any) -> None:
    controller = _controller(conn)
    engine = FakeEngine(script=[[TextDelta("não deveria"), Done()]])
    chat = ChatController(engine, observe=controller.handle_text)

    asyncio.run(chat.submit("observe minha semana"))

    assert engine.calls == []
    assert controller.property("active") is True
    assert [m["role"] for m in chat.messages] == ["user", "assistant"]
    assert chat.messages[-1]["content"] == STARTED_REPLY


def test_clear_all_stops_and_empties_store(qapp: Any, conn: Any) -> None:
    controller = _controller(conn)
    controller.toggle()
    conn.execute(
        "INSERT INTO observe_events (session_id, source, kind, occurred_at, detail) "
        "VALUES (1, 'historico', 'comando', '2026-12-10T08:00:00+00:00', '{}')"
    )

    controller.clearAll()

    assert controller.property("active") is False
    assert conn.execute("SELECT COUNT(*) FROM observe_events").fetchone()[0] == 0


def test_screen_toggle_and_indicator_follow_state(qapp: Any, conn: Any) -> None:
    controller = _controller(conn)
    chat = ChatController(FakeEngine())
    qml = QQmlApplicationEngine()
    qml.rootContext().setContextProperty("chat", chat)
    qml.rootContext().setContextProperty("observe", controller)
    qml.load(QUrl.fromLocalFile(str(QML_MAIN)))
    roots = qml.rootObjects()
    assert roots, "Main.qml não carregou"
    root: QObject = roots[0]

    toggle = root.findChild(QObject, "observeToggle")
    indicator = root.findChild(QObject, "observeIndicator")
    assert toggle is not None and indicator is not None
    assert indicator.property("visible") is False

    QMetaObject.invokeMethod(toggle, "click", Qt.ConnectionType.DirectConnection)

    assert controller.property("active") is True
    assert indicator.property("visible") is True
    assert str(indicator.property("text")).startswith("Observação ligada")


def test_plain_text_is_recorded_as_message_only_while_on(qapp: Any, conn: Any) -> None:
    session = ObservationSession(ObserveRepository(conn))
    controller = ObserveController(session, history=JarbasHistoryCollector(session))

    controller.handle_text("que horas são")
    assert conn.execute("SELECT COUNT(*) FROM observe_events").fetchone()[0] == 0

    session.start()
    controller.handle_text("que horas são")
    rows = conn.execute("SELECT kind, detail FROM observe_events").fetchall()
    assert [tuple(r) for r in rows] == [("mensagem", "{}")]
