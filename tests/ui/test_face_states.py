"""Estados, cores, volume e linha de voz do rosto (AC004-AC007 e AC010 da spec neural-face)."""

import math
from typing import Any

import pytest
from PySide6.QtCore import QObject
from PySide6.QtQml import QQmlApplicationEngine
from pytestqt.qtbot import QtBot

STATES = ("idle", "listening", "thinking", "speaking")


@pytest.fixture
def face(face_harness: tuple[QQmlApplicationEngine, QObject, list[str]]) -> Any:
    _qml, root, _warnings = face_harness
    found = root.findChild(QObject, "face")
    assert found is not None
    return found


def test_ac004_each_state_is_shown_with_its_own_colour(face: Any) -> None:
    colours = set()
    for state in STATES:
        face.setProperty("faceState", state)
        assert face.property("shownState") == state
        colours.add(face.property("stateColor").name())

    assert len(colours) == len(STATES)


def test_ac004_colour_changes_smoothly(qtbot: QtBot, face: Any) -> None:
    start = face.property("neuralColor").name()

    face.setProperty("faceState", "speaking")

    assert face.property("neuralColor").name() != face.property("stateColor").name()
    target = face.property("stateColor").name()
    qtbot.waitUntil(lambda: face.property("neuralColor").name() == target, timeout=2000)
    assert target != start


def test_ac005_mouth_follows_volume_when_speaking(qtbot: QtBot, face: Any) -> None:
    face.setProperty("faceState", "speaking")
    face.setProperty("amplitude", 1.0)
    qtbot.waitUntil(lambda: face.property("mouthLevel") == pytest.approx(1.0), timeout=2000)

    face.setProperty("amplitude", 0.5)
    qtbot.waitUntil(lambda: face.property("mouthLevel") == pytest.approx(0.5), timeout=2000)

    face.setProperty("amplitude", 0.0)
    qtbot.waitUntil(lambda: face.property("mouthLevel") == pytest.approx(0.0), timeout=2000)


def test_ac005_mouth_barely_moves_when_listening(qtbot: QtBot, face: Any) -> None:
    face.setProperty("faceState", "listening")
    face.setProperty("amplitude", 1.0)

    qtbot.waitUntil(lambda: face.property("smoothLevel") == pytest.approx(1.0), timeout=2000)
    assert face.property("mouthLevel") == pytest.approx(0.25)


def test_ac005_mouth_stays_closed_when_idle_or_thinking(qtbot: QtBot, face: Any) -> None:
    face.setProperty("amplitude", 1.0)
    for state in ("idle", "thinking"):
        face.setProperty("faceState", state)
        qtbot.waitUntil(lambda: face.property("mouthLevel") == 0.0, timeout=2000)


@pytest.mark.parametrize(("value", "expected"), [(2.5, 1.0), (-1.0, 0.0), (math.nan, 0.0)])
def test_ac006_volume_is_clamped(face: Any, value: float, expected: float) -> None:
    face.setProperty("amplitude", value)

    assert face.property("level") == expected


def test_ac007_unknown_state_is_shown_as_idle_without_error(
    face_harness: tuple[QQmlApplicationEngine, QObject, list[str]], face: Any
) -> None:
    _qml, _root, warnings = face_harness
    face.setProperty("faceState", "dançando")

    assert face.property("shownState") == "idle"
    assert warnings == []


def test_ac010_voice_ring_takes_the_shape_of_each_sound(qtbot: QtBot, face: Any) -> None:
    face.setProperty("faceState", "speaking")
    face.setProperty("amplitude", 1.0)
    qtbot.waitUntil(lambda: face.property("smoothLevel") == pytest.approx(1.0), timeout=2000)

    shapes = {}
    for viseme in ("open", "round", "wide", "closed"):
        face.setProperty("viseme", viseme)
        shapes[viseme] = (face.property("mouthLevel"), face.property("mouthWidth"))

    assert shapes["open"][0] == pytest.approx(1.0)  # A: bem aberta
    assert shapes["closed"][0] == pytest.approx(0.0)  # M, B, P: fechada
    assert shapes["round"][1] < 1.0 < shapes["wide"][1]  # O e U estreitam; E e I esticam


def test_ac010_without_phonemes_the_ring_follows_the_volume(qtbot: QtBot, face: Any) -> None:
    face.setProperty("faceState", "speaking")
    face.setProperty("viseme", "")
    face.setProperty("amplitude", 0.5)
    qtbot.waitUntil(lambda: face.property("mouthLevel") == pytest.approx(0.5), timeout=2000)

    face.setProperty("viseme", "desconhecido")
    assert face.property("mouthLevel") == pytest.approx(0.5)
    assert face.property("mouthWidth") == pytest.approx(1.0)


def test_ac010_mouth_shape_is_ignored_outside_speech(face: Any) -> None:
    face.setProperty("viseme", "open")
    for state in ("idle", "thinking"):
        face.setProperty("faceState", state)
        assert face.property("mouthLevel") == 0.0
