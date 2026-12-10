"""Componente do rosto Matrix: geração da figura, chuva e carga da tela offscreen."""

import ast
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from PySide6.QtCore import QObject
from PySide6.QtGui import QImage, QPainter
from PySide6.QtQml import QQmlApplicationEngine
from pytestqt.qtbot import QtBot

from jarbas.ui.face.item import NeuralFaceItem, _fit_face, compose
from jarbas.ui.face.matrix import (
    FACE_ASPECT,
    GLYPHS,
    GRID_NORMAL,
    build_figure,
    eye_boxes,
    frame,
    glasses_ring_box,
    glyph_indices,
    mean_light,
    rain,
)

FACE_DIR = Path(__file__).resolve().parents[2] / "src" / "jarbas" / "ui" / "face"


def _face(root: QObject) -> QObject:
    face = root.findChild(QObject, "face")
    assert face is not None
    return face


def test_ac001_screen_loads_offscreen_without_qml_errors(
    qtbot: QtBot, face_harness: tuple[QQmlApplicationEngine, QObject, list[str]]
) -> None:
    _qml, root, warnings = face_harness
    face: Any = _face(root)

    qtbot.waitUntil(lambda: face.property("columnCount") == GRID_NORMAL.cols, timeout=2000)

    assert warnings == []


def test_ac003_figure_and_frames_are_deterministic() -> None:
    first = build_figure(low_power=False)
    second = build_figure(low_power=False)

    assert np.array_equal(first.light, second.light)
    assert np.array_equal(glyph_indices(first, 2.5), glyph_indices(second, 2.5))
    for a, b in zip(
        frame(first, 2.5, mouth_open=0.3), frame(second, 2.5, mouth_open=0.3), strict=True
    ):
        assert np.array_equal(a, b)


def test_face_is_lit_in_the_middle_and_dark_at_the_edges() -> None:
    figure = build_figure()

    forehead = mean_light(figure, 0.0, (0.47, 0.18, 0.53, 0.24))
    corner = mean_light(figure, 0.0, (0.0, 0.0, 0.08, 0.1))

    assert forehead > 0.5
    assert corner == pytest.approx(0.0, abs=1e-3)


def test_eyes_are_in_shadow() -> None:
    figure = build_figure()
    forehead = mean_light(figure, 0.0, (0.47, 0.18, 0.53, 0.24))

    for box in eye_boxes():
        assert mean_light(figure, 0.0, box) < forehead * 0.5


def test_round_glasses_frames_are_brighter_than_the_eyes() -> None:
    figure = build_figure()

    for side, eye in zip((-1, 1), eye_boxes(), strict=True):
        assert mean_light(figure, 0.0, glasses_ring_box(side)) > 2 * mean_light(figure, 0.0, eye)


def test_shirt_is_bright_and_tie_is_dark() -> None:
    figure = build_figure()

    shirt = mean_light(figure, 0.0, (0.47, 0.88, 0.49, 0.95))
    tie = mean_light(figure, 0.0, (0.497, 0.88, 0.503, 0.95))

    assert shirt > 3 * tie


def test_rain_falls_leaving_a_fading_trail() -> None:
    figure = build_figure()
    fade, heads = rain(figure, 1.0)
    later_fade, later_heads = rain(figure, 1.2)

    assert heads.sum() > 0
    assert fade.min() >= 0.0 and fade.max() <= 1.0
    assert not np.array_equal(heads, later_heads)  # as cabeças descem
    # Logo acima de cada cabeça há rastro aceso.
    rows, cols = np.nonzero(heads[1:, :])
    assert (fade[rows, cols] > 0.5).mean() > 0.8


def test_glyphs_change_over_time() -> None:
    figure = build_figure()
    seen = {int(glyph_indices(figure, t / 10)[10, 20]) for t in range(400)}

    assert len(seen) > 3
    assert all(0 <= g < len(GLYPHS) for g in seen)


def test_face_module_does_not_import_engines_or_voice() -> None:
    forbidden = ("jarbas.engines", "jarbas.voice", "claude_agent_sdk", "google")
    for path in FACE_DIR.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for name in names:
                assert not name.startswith(forbidden), f"{path.name} importa {name}"


def test_fit_keeps_face_aspect_and_centres_it() -> None:
    x, y, w, h = _fit_face(1200.0, 400.0)

    assert w / h == pytest.approx(FACE_ASPECT)
    assert h == pytest.approx(400.0)
    assert x == pytest.approx((1200.0 - w) / 2)
    assert y == pytest.approx(0.0)


def test_compose_tints_each_cell_and_never_overflows() -> None:
    atlas = np.full((2, 3, 2), 255, dtype=np.uint8)
    glyphs = np.array([[0, 1]], dtype=np.uint32)
    green = np.array([[1.0, 0.0]], dtype=np.float32)
    white = np.array([[1.0, 0.0]], dtype=np.float32)

    image = compose(atlas, glyphs, green, white)

    assert image.shape == (3, 4, 3)
    assert image[0, 0, 1] == 255  # verde limitado ao máximo, sem dar a volta
    assert image[0, 0, 0] < 255 and image[0, 0, 0] > 150  # cabeça clara, não magenta
    assert image[:, 2:].max() == 0  # célula apagada


def _painted(low_power: bool, seconds: float = 0.0) -> QImage:
    item = NeuralFaceItem()
    item.setWidth(640)
    item.setHeight(448)
    item.setProperty("lowPower", low_power)
    for _ in range(round(seconds / 0.05)):
        item.advance(0.05)
    image = QImage(640, 448, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    painter = QPainter(image)
    item.paint(painter)
    painter.end()
    return image


def _green_sum(image: QImage, box: tuple[float, float, float, float]) -> float:
    x0, y0, x1, y1 = box
    total = 0
    for y in range(round(y0 * image.height()), round(y1 * image.height())):
        for x in range(round(x0 * image.width()), round(x1 * image.width()), 2):
            total += image.pixelColor(x, y).green()
    return total


def test_face_is_actually_drawn_in_both_modes(qapp: Any) -> None:
    """Guarda contra o rosto invisível: o rosto acende bem mais que o fundo."""
    for low_power in (False, True):
        image = _painted(low_power)
        face = _green_sum(image, (0.42, 0.18, 0.58, 0.3))
        background = _green_sum(image, (0.02, 0.18, 0.18, 0.3))
        assert face > 2 * background > 0


def test_rain_moves_between_frames(qapp: Any) -> None:
    assert _painted(low_power=False) != _painted(low_power=False, seconds=0.5)
