"""Componente do rosto (F2-T02): geração do grafo e carga da tela offscreen."""

import ast
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject
from PySide6.QtQml import QQmlApplicationEngine
from pytestqt.qtbot import QtBot

from jarbas.ui.face.graph import NORMAL_NODE_COUNT, build_face_graph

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

    qtbot.waitUntil(lambda: face.property("nodeCount") == NORMAL_NODE_COUNT, timeout=2000)

    assert face.property("nodeCount") == NORMAL_NODE_COUNT == 300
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
