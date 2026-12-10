"""Rosto em rede neural (NeuralFace.qml): carga offscreen, desenho e isolamento."""

import json
from pathlib import Path

from PySide6.QtCore import QObject
from PySide6.QtQml import QJSEngine, QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from pytestqt.qtbot import QtBot

QML_DIR = Path(__file__).resolve().parents[2] / "src" / "jarbas" / "ui" / "qml"
FACE_QML = QML_DIR / "NeuralFace.qml"
MESH_JS = QML_DIR / "faceMesh.js"


def _build_mesh() -> dict[str, list[float]]:
    """Roda faceMesh.js num motor JavaScript à parte e devolve a malha gerada."""
    engine = QJSEngine()
    source = MESH_JS.read_text(encoding="utf-8").replace(".pragma library", "")
    result = engine.evaluate(
        source + "\nJSON.stringify({xs: mesh.xs, ys: mesh.ys, ea: mesh.ea, eb: mesh.eb})"
    )
    assert not result.isError(), result.toString()
    data: dict[str, list[float]] = json.loads(result.toString())
    return data


def _face(root: QObject) -> QObject:
    face = root.findChild(QObject, "face")
    assert face is not None
    return face


def test_ac001_screen_loads_offscreen_without_qml_errors(
    qtbot: QtBot, face_harness: tuple[QQmlApplicationEngine, QObject, list[str]]
) -> None:
    _qml, root, warnings = face_harness
    face = _face(root)

    qtbot.waitUntil(lambda: face.property("paintCount") > 2, timeout=3000)

    assert face.property("nodeCount") == 481
    assert face.property("edgeCount") == 7848
    assert warnings == []


def test_ac003_mesh_is_the_same_on_every_run_and_inside_the_face() -> None:
    """A semente é fixa: duas gerações dão a mesma malha, toda dentro da área do desenho."""
    first = _build_mesh()
    second = _build_mesh()
    n = len(first["xs"])

    assert first == second
    assert n == 481
    assert all(-3.3 <= x <= 3.3 for x in first["xs"])
    assert all(-4.4 <= y <= 4.4 for y in first["ys"])
    assert all(0 <= a < n and 0 <= b < n for a, b in zip(first["ea"], first["eb"], strict=True))


def test_ac009_face_only_receives_state_and_volume() -> None:
    """O componente não fala com o chat, a voz nem os motores: só recebe propriedades."""
    source = FACE_QML.read_text(encoding="utf-8") + MESH_JS.read_text(encoding="utf-8")

    for name in ("chat.", "voice.", "wake.", "settings.", "observe."):
        assert name not in source


def test_face_is_actually_drawn(
    qtbot: QtBot, face_harness: tuple[QQmlApplicationEngine, QObject, list[str]]
) -> None:
    """Guarda contra o rosto invisível: a janela de teste ganha pixels coloridos."""
    _qml, root, _warnings = face_harness
    face = _face(root)
    qtbot.waitUntil(lambda: face.property("paintCount") > 2, timeout=3000)
    assert isinstance(root, QQuickWindow)

    image = root.grabWindow()
    lit = sum(
        1
        for y in range(0, image.height(), 4)
        for x in range(0, image.width(), 4)
        if image.pixelColor(x, y).blue() > 120
    )

    assert lit > 50
