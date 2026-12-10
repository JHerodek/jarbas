"""Rosto do Jarbas (EnergyOrb.qml): carga offscreen, desenho e isolamento."""

from pathlib import Path

from PySide6.QtCore import QObject
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from pytestqt.qtbot import QtBot

FACE_QML = Path(__file__).resolve().parents[2] / "src" / "jarbas" / "ui" / "qml" / "EnergyOrb.qml"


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

    assert face.property("particleCount") == 520
    assert warnings == []


def test_ac009_face_only_receives_state_volume_and_mouth_shape() -> None:
    """O componente não fala com o chat, a voz nem os motores: só recebe propriedades."""
    source = FACE_QML.read_text(encoding="utf-8")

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
