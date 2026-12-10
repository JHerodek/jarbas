"""Componente do rosto (F2-T02): geração do grafo e carga da tela offscreen."""

import ast
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import QObject
from PySide6.QtGui import QImage, QPainter
from PySide6.QtQml import QQmlApplicationEngine
from pytestqt.qtbot import QtBot

from jarbas.ui.face.animation import MOUTH_CENTER_Y
from jarbas.ui.face.graph import MAX_NODES_NORMAL, build_face_graph
from jarbas.ui.face.item import NeuralFaceItem, _fit_face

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

    expected = build_face_graph(low_power=False).node_count
    qtbot.waitUntil(lambda: face.property("nodeCount") == expected, timeout=2000)

    assert face.property("nodeCount") == expected <= MAX_NODES_NORMAL
    assert warnings == []


def test_ac003_graph_is_deterministic() -> None:
    first = build_face_graph(low_power=False)
    second = build_face_graph(low_power=False)

    assert first == second


def test_graph_nodes_stay_inside_unit_square_and_edges_are_valid() -> None:
    graph = build_face_graph(low_power=False)

    assert all(0.0 <= n.x <= 1.0 and 0.0 <= n.y <= 1.0 for n in graph.nodes)
    assert all(0 <= a < b < graph.node_count for a, b in graph.edges)
    assert len(set(graph.edges)) == len(graph.edges)


def test_mouth_nodes_exist_for_later_animation() -> None:
    graph = build_face_graph(low_power=False)

    assert sum(1 for n in graph.nodes if n.group == "mouth") > 0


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


def test_face_draws_edges_offscreen(
    qtbot: QtBot, face_harness: tuple[QQmlApplicationEngine, QObject, list[str]]
) -> None:
    _qml, root, _warnings = face_harness
    face: Any = _face(root)

    assert face.property("edgeCount") > 0


def test_anatomy_has_every_facial_part() -> None:
    groups = {n.group for n in build_face_graph(low_power=True).nodes}

    assert {
        "outline",
        "eye_left",
        "eye_right",
        "brow_left",
        "brow_right",
        "nose",
        "mouth",
    } <= groups


def test_face_is_left_right_symmetric() -> None:
    nodes = [n for n in build_face_graph(low_power=True).nodes if n.group != "fill"]
    points = {(round(n.x, 6), round(n.y, 6)) for n in nodes}

    assert all((round(1.0 - x, 6), y) in points for x, y in points)


def test_every_node_is_connected() -> None:
    graph = build_face_graph(low_power=False)
    linked = {i for edge in graph.edges for i in edge}

    assert linked == set(range(graph.node_count))


def test_mouth_has_nodes_above_and_below_its_centre_line() -> None:
    mouth = [n for n in build_face_graph().nodes if n.group == "mouth"]

    assert any(n.y < MOUTH_CENTER_Y for n in mouth)
    assert any(n.y > MOUTH_CENTER_Y for n in mouth)


def test_fit_keeps_face_aspect_and_centres_it() -> None:
    x, y, w, h = _fit_face(600.0, 400.0)

    assert w / h == pytest.approx(500 / 600)
    assert h == pytest.approx(400.0)
    assert x == pytest.approx((600.0 - w) / 2)
    assert y == pytest.approx(0.0)


def _painted(low_power: bool) -> QImage:
    item = NeuralFaceItem()
    item.setWidth(500)
    item.setHeight(600)
    item.setProperty("lowPower", low_power)
    image = QImage(500, 600, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    painter = QPainter(image)
    item.paint(painter)
    painter.end()
    return image


def _lit_pixels(image: QImage) -> int:
    return sum(
        1
        for y in range(0, image.height(), 2)
        for x in range(0, image.width(), 2)
        if image.pixelColor(x, y).alpha() > 0
    )


def test_face_is_actually_drawn_in_both_modes(qapp: Any) -> None:
    """Guarda contra o rosto invisível: o desenho precisa acender pixels em torno dos nós."""
    normal = _painted(low_power=False)
    low = _painted(low_power=True)

    assert _lit_pixels(normal) > 2000
    assert _lit_pixels(low) > 1000
    # O nó do topo da cabeça (primeiro do contorno) fica aceso.
    top = build_face_graph().nodes[0]
    assert normal.pixelColor(round(top.x * 500), round(top.y * 600)).alpha() > 0
