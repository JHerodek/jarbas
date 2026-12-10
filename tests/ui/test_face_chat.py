"""O rosto reage ao chat (F2-T04): thinking ao enviar, speaking com a resposta, idle no fim."""

from pathlib import Path
from typing import Any

import qasync
from PySide6.QtCore import QObject, QUrl
from PySide6.QtQml import QQmlApplicationEngine

from jarbas.engines.base import Done, EngineError, EngineQuotaExceeded, TextDelta
from jarbas.engines.fake import FakeEngine
from jarbas.ui.chat import ChatController

QML_MAIN = Path(__file__).resolve().parents[2] / "src" / "jarbas" / "ui" / "qml" / "Main.qml"


def _record_states(controller: ChatController) -> list[str]:
    seen: list[str] = []
    controller.faceStateChanged.connect(lambda: seen.append(controller.faceState))
    return seen


def test_reply_goes_thinking_speaking_idle(loop: qasync.QEventLoop, qapp: Any) -> None:
    engine = FakeEngine(script=[[TextDelta("Boa "), TextDelta("noite."), Done()]])
    controller = ChatController(engine)
    seen = _record_states(controller)
    assert controller.faceState == "idle"

    loop.run_until_complete(controller.submit("oi"))

    assert seen == ["thinking", "speaking", "idle"]


def test_engine_error_returns_face_to_idle(loop: qasync.QEventLoop, qapp: Any) -> None:
    engine = FakeEngine(script=[EngineError("falhou")])
    controller = ChatController(engine)
    seen = _record_states(controller)

    loop.run_until_complete(controller.submit("oi"))

    assert seen == ["thinking", "idle"]


def test_quota_error_returns_face_to_idle(loop: qasync.QEventLoop, qapp: Any) -> None:
    engine = FakeEngine(script=[EngineQuotaExceeded("sem cota")])
    controller = ChatController(engine)
    seen = _record_states(controller)

    loop.run_until_complete(controller.submit("oi"))

    assert seen == ["thinking", "idle"]


def test_face_widget_follows_chat_states(loop: qasync.QEventLoop, qapp: Any) -> None:
    qml = QQmlApplicationEngine()
    engine = FakeEngine(script=[[TextDelta("Pois não."), Done()]])
    controller = ChatController(engine)
    qml.rootContext().setContextProperty("chat", controller)
    qml.load(QUrl.fromLocalFile(str(QML_MAIN)))
    roots = qml.rootObjects()
    assert roots
    face = roots[0].findChild(QObject, "face")
    assert face is not None
    assert face.property("faceState") == "idle"

    loop.run_until_complete(controller.submit("olá"))

    assert face.property("faceState") == "idle"
    qml.deleteLater()
