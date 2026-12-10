"""Modo leve do rosto: menos nós e conexões (AC002 de specs/features/neural-face)."""

from pathlib import Path

from PySide6.QtCore import QObject, QUrl
from PySide6.QtQml import QQmlApplicationEngine
from pytestqt.qtbot import QtBot

from jarbas.engines.fake import FakeEngine
from jarbas.ui.chat import ChatController
from jarbas.ui.face.graph import LOW_POWER_NODE_COUNT, NORMAL_NODE_COUNT, build_face_graph

QML_MAIN = Path(__file__).resolve().parents[2] / "src" / "jarbas" / "ui" / "qml" / "Main.qml"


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


def test_low_power_face_refreshes_at_30_fps_and_normal_at_60(
    face_harness: tuple[QQmlApplicationEngine, QObject, list[str]],
) -> None:
    _qml, root, _warnings = face_harness
    face = root.findChild(QObject, "face")
    assert face is not None

    assert face.property("frameIntervalMs") == 16
    face.setProperty("lowPower", True)
    assert face.property("frameIntervalMs") == 33


def test_config_low_power_reaches_the_face(qapp: object, tmp_path: Path) -> None:

    qml = QQmlApplicationEngine()
    controller = ChatController(FakeEngine(), face_low_power=True)
    qml.rootContext().setContextProperty("chat", controller)
    qml.load(QUrl.fromLocalFile(str(QML_MAIN)))
    roots = qml.rootObjects()
    assert roots
    face = roots[0].findChild(QObject, "face")
    assert face is not None

    assert face.property("lowPower") is True
    assert face.property("nodeCount") == LOW_POWER_NODE_COUNT
    qml.deleteLater()
