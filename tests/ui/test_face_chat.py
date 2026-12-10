"""Rosto reagindo ao chat e ao microfone (AC008 de specs/features/neural-face)."""

import asyncio
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import qasync
from PySide6.QtCore import QObject, QUrl
from PySide6.QtQml import QQmlApplicationEngine

from jarbas.engines.base import Done, EngineError, EngineQuotaExceeded, TextDelta
from jarbas.engines.fake import FakeEngine
from jarbas.ui.chat import ChatController

QML_MAIN = Path(__file__).resolve().parents[2] / "src" / "jarbas" / "ui" / "qml" / "Main.qml"


@pytest.fixture
def loop(qapp: Any) -> Iterator[qasync.QEventLoop]:
    loop = qasync.QEventLoop(qapp)
    asyncio.set_event_loop(loop)
    yield loop
    asyncio.set_event_loop(None)
    loop.close()


def _record_states(controller: ChatController) -> list[str]:
    states: list[str] = []
    controller.faceStateChanged.connect(lambda: states.append(controller.faceState))
    return states


def test_ac008_send_then_reply_then_end_goes_thinking_speaking_idle(
    loop: qasync.QEventLoop,
) -> None:
    engine = FakeEngine(script=[[TextDelta("Boa noite, "), TextDelta("senhor."), Done()]])
    controller = ChatController(engine)
    states = _record_states(controller)

    loop.run_until_complete(controller.submit("oi"))

    assert states == ["thinking", "speaking", "idle"]
    assert controller.faceState == "idle"


def test_ac008_engine_error_returns_to_idle_without_speaking(loop: qasync.QEventLoop) -> None:
    engine = FakeEngine(script=[EngineError("falhou")])
    controller = ChatController(engine)
    states = _record_states(controller)

    loop.run_until_complete(controller.submit("oi"))

    assert states == ["thinking", "idle"]


def test_ac008_quota_error_returns_to_idle(loop: qasync.QEventLoop) -> None:
    engine = FakeEngine(script=[EngineQuotaExceeded("sem cota")])
    controller = ChatController(engine)
    states = _record_states(controller)

    loop.run_until_complete(controller.submit("oi"))

    assert states == ["thinking", "idle"]


def test_empty_message_does_not_change_face_state(loop: qasync.QEventLoop) -> None:
    controller = ChatController(FakeEngine())
    states = _record_states(controller)

    loop.run_until_complete(controller.submit("   "))

    assert states == []


def test_listening_shows_while_the_microphone_records() -> None:
    controller = ChatController(FakeEngine())
    states = _record_states(controller)

    controller.setListening(True)
    controller.setMicLevel(0.7)
    assert controller.amplitude == pytest.approx(0.7)
    controller.setListening(False)

    assert states == ["listening", "idle"]
    assert controller.amplitude == 0.0


def test_listening_does_not_interrupt_a_reply() -> None:
    controller = ChatController(FakeEngine())
    controller._set_face_state("thinking")
    states = _record_states(controller)

    controller.setListening(True)
    controller.setMicLevel(0.9)
    controller.setListening(False)

    assert states == []
    assert controller.amplitude == 0.0


def test_mic_level_is_clamped() -> None:
    controller = ChatController(FakeEngine())
    controller.setListening(True)

    controller.setMicLevel(3.0)

    assert controller.amplitude == 1.0


def _load_screen(controller: ChatController) -> tuple[QQmlApplicationEngine, QObject]:
    qml = QQmlApplicationEngine()
    qml.rootContext().setContextProperty("chat", controller)
    qml.load(QUrl.fromLocalFile(str(QML_MAIN)))
    roots = qml.rootObjects()
    assert roots, "Main.qml não carregou"
    return qml, roots[0]


def test_main_screen_shows_the_face_following_the_chat_state(
    loop: qasync.QEventLoop, qapp: Any
) -> None:
    controller = ChatController(FakeEngine(script=[[TextDelta("Sim."), Done()]]))
    _qml, root = _load_screen(controller)
    face = root.findChild(QObject, "face")
    assert face is not None
    assert face.property("faceState") == "idle"

    seen: list[Any] = []
    controller.faceStateChanged.connect(lambda: seen.append(face.property("faceState")))
    loop.run_until_complete(controller.submit("oi"))

    assert seen == ["thinking", "speaking", "idle"]


@pytest.mark.parametrize("low_power", [False, True])
def test_main_screen_passes_low_power_from_config_to_the_face(qapp: Any, low_power: bool) -> None:
    controller = ChatController(FakeEngine(), low_power=low_power)
    _qml, root = _load_screen(controller)
    face = root.findChild(QObject, "face")
    assert face is not None

    assert face.property("lowPower") is low_power
