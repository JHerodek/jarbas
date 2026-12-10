"""Modo leve do rosto: menos nós e conexões (AC002 de specs/features/neural-face)."""

from PySide6.QtCore import QObject
from PySide6.QtQml import QQmlApplicationEngine
from pytestqt.qtbot import QtBot

from jarbas.ui.face.graph import LOW_POWER_NODE_COUNT, NORMAL_NODE_COUNT, build_face_graph


def test_ac002_low_power_graph_has_fewer_nodes_and_edges() -> None:
    normal = build_face_graph(low_power=False)
    low = build_face_graph(low_power=True)

    assert low.node_count == LOW_POWER_NODE_COUNT == 120
    assert normal.node_count == NORMAL_NODE_COUNT == 300
    assert len(low.edges) < len(normal.edges)


def test_ac002_switching_to_low_power_reduces_node_count(
    qtbot: QtBot, face_harness: tuple[QQmlApplicationEngine, QObject, list[str]]
) -> None:
    _qml, root, _warnings = face_harness
    face = root.findChild(QObject, "face")
    assert face is not None
    qtbot.waitUntil(lambda: face.property("nodeCount") == NORMAL_NODE_COUNT)

    face.setProperty("lowPower", True)

    qtbot.waitUntil(lambda: face.property("nodeCount") == LOW_POWER_NODE_COUNT)
