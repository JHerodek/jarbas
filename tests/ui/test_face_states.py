"""Animações por estado e boca pela amplitude do rosto (F2-T03; AC004 a AC007 da spec)."""

import math
from typing import Any

import pytest
from PySide6.QtCore import QObject
from PySide6.QtQml import QQmlApplicationEngine
from pytestqt.qtbot import QtBot

from jarbas.ui.face.animation import (
    MAX_MOUTH_OPEN,
    MOUTH_CENTER_Y,
    MOUTH_HALF_HEIGHT_NORM,
    TRANSITION_S,
    clamp_amplitude,
    idle_pulse,
    is_valid_state,
    mouth_offset,
    ramp_towards,
    thinking_wave,
)
from jarbas.ui.face.graph import FaceNode, build_face_graph


@pytest.fixture
def canvas(qtbot: QtBot, face_harness: tuple[QQmlApplicationEngine, QObject, list[str]]) -> Any:
    _qml, root, _warnings = face_harness
    face = root.findChild(QObject, "face")
    assert face is not None
    found = face.findChild(QObject, "canvas")
    assert found is not None
    return found


def _advance(canvas: Any, seconds: float) -> None:
    # Passos pequenos, como o Timer da tela: o item limita cada passo a 0,1 s.
    steps = max(1, round(seconds / 0.05))
    for _ in range(steps):
        canvas.advance(seconds / steps)


def test_ac004_each_state_updates_face_state(canvas: Any) -> None:
    for state in ("thinking", "speaking", "idle"):
        canvas.setProperty("faceState", state)
        assert canvas.property("faceState") == state


def test_ac005_mouth_opens_with_amplitude_and_closes_at_zero(canvas: Any) -> None:
    canvas.setProperty("faceState", "speaking")
    canvas.setProperty("amplitude", 1.0)
    _advance(canvas, TRANSITION_S + 0.01)

    opened = canvas.mouth_positions()
    base = [(n.x, n.y) for n in build_face_graph().nodes if n.group == "mouth"]
    top = [i for i, (_, y) in enumerate(base) if y < MOUTH_CENTER_Y]
    bottom = [i for i, (_, y) in enumerate(base) if y > MOUTH_CENTER_Y]
    assert top and bottom
    assert all(opened[i][1] < base[i][1] for i in top)
    assert all(opened[i][1] > base[i][1] for i in bottom)

    canvas.setProperty("amplitude", 0.0)
    _advance(canvas, TRANSITION_S + 0.01)
    closed = canvas.mouth_positions()
    assert [c for pt in closed for c in pt] == pytest.approx([c for pt in base for c in pt])


def test_ac005_mouth_offset_is_proportional_to_amplitude() -> None:
    node = FaceNode(x=0.5, y=MOUTH_CENTER_Y - MOUTH_HALF_HEIGHT_NORM, group="mouth")

    full = mouth_offset(node, 1.0)
    half = mouth_offset(node, 0.5)

    assert full == pytest.approx(-MAX_MOUTH_OPEN)
    assert half == pytest.approx(full / 2)
    assert mouth_offset(node, 0.0) == 0.0
    assert mouth_offset(FaceNode(x=0.5, y=0.3, group="outline"), 1.0) == 0.0


def test_ac006_amplitude_is_clamped(canvas: Any) -> None:
    canvas.setProperty("amplitude", 2.5)
    assert canvas.property("amplitude") == 1.0

    canvas.setProperty("amplitude", -1.0)
    assert canvas.property("amplitude") == 0.0


def test_ac006_clamp_handles_nan() -> None:
    assert clamp_amplitude(math.nan) == 0.0
    assert clamp_amplitude(0.25) == 0.25


def test_ac007_invalid_state_keeps_current_and_does_not_raise(canvas: Any) -> None:
    canvas.setProperty("faceState", "thinking")

    canvas.setProperty("faceState", "dançando")

    assert canvas.property("faceState") == "thinking"
    assert not is_valid_state("dançando")


def test_transition_takes_300_ms_and_does_not_overshoot() -> None:
    assert TRANSITION_S == 0.3
    value = 0.0
    value = ramp_towards(value, 1.0, 0.15)
    assert value == pytest.approx(0.5)
    value = ramp_towards(value, 1.0, 1.0)
    assert value == 1.0


def test_idle_pulse_and_thinking_wave_stay_in_range() -> None:
    for step in range(200):
        t = step * 0.05
        assert 0.0 <= idle_pulse(t) <= 1.0
        assert 0.0 <= thinking_wave(step / 200, t) <= 1.0
