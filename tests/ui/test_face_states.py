"""Animações por estado e boca pela amplitude do rosto (AC004 a AC007 da spec)."""

import math
from typing import Any

import pytest
from PySide6.QtCore import QObject
from PySide6.QtQml import QQmlApplicationEngine
from pytestqt.qtbot import QtBot

from jarbas.ui.face.animation import (
    MAX_MOUTH_OPEN,
    THINKING_SPEEDUP,
    TRANSITION_S,
    clamp_amplitude,
    idle_pulse,
    is_valid_state,
    mouth_opening,
    rain_speed,
    ramp_towards,
    thinking_wave,
)
from jarbas.ui.face.matrix import build_figure, mean_light, mouth_box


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
    assert canvas.mouth_gap() == 0.0

    canvas.setProperty("faceState", "speaking")
    canvas.setProperty("amplitude", 1.0)
    _advance(canvas, TRANSITION_S + 0.01)
    assert canvas.mouth_gap() == pytest.approx(MAX_MOUTH_OPEN)

    canvas.setProperty("amplitude", 0.5)
    assert canvas.mouth_gap() == pytest.approx(MAX_MOUTH_OPEN / 2)

    canvas.setProperty("amplitude", 0.0)
    assert canvas.mouth_gap() == 0.0


def test_ac005_mouth_stays_closed_outside_speaking(canvas: Any) -> None:
    canvas.setProperty("faceState", "thinking")
    canvas.setProperty("amplitude", 1.0)
    _advance(canvas, TRANSITION_S + 0.01)

    assert canvas.mouth_gap() == 0.0


def test_ac005_mouth_opening_is_proportional_to_amplitude() -> None:
    assert mouth_opening(1.0) == pytest.approx(MAX_MOUTH_OPEN)
    assert mouth_opening(0.5) == pytest.approx(MAX_MOUTH_OPEN / 2)
    assert mouth_opening(0.0) == 0.0
    assert mouth_opening(3.0) == pytest.approx(MAX_MOUTH_OPEN)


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


def test_rain_speeds_up_while_thinking_without_jumping(canvas: Any) -> None:
    _advance(canvas, 1.0)
    idle_step = canvas.rain_clock()
    _advance(canvas, 1.0)
    assert canvas.rain_clock() - idle_step == pytest.approx(1.0)

    canvas.setProperty("faceState", "thinking")
    before = canvas.rain_clock()
    canvas.advance(0.016)
    assert canvas.rain_clock() - before < 0.016 * THINKING_SPEEDUP  # acelera aos poucos
    _advance(canvas, TRANSITION_S + 0.01)
    before = canvas.rain_clock()
    _advance(canvas, 1.0)
    assert canvas.rain_clock() - before == pytest.approx(THINKING_SPEEDUP)


def test_rain_speed() -> None:
    assert rain_speed(0.0) == 1.0
    assert rain_speed(1.0) == THINKING_SPEEDUP


def test_ac005_open_mouth_darkens_the_mouth_area() -> None:
    figure = build_figure()

    closed = mean_light(figure, 0.0, mouth_box())
    half = mean_light(figure, 0.5, mouth_box())
    opened = mean_light(figure, 1.0, mouth_box())

    assert closed > half > opened
