"""Modo leve do rosto: menos células e quadros (AC002 de specs/features/neural-face)."""

from PySide6.QtCore import QObject
from PySide6.QtQml import QQmlApplicationEngine
from pytestqt.qtbot import QtBot

from jarbas.ui.face.matrix import GRID_LOW_POWER, GRID_NORMAL, build_figure


def test_ac002_low_power_has_fewer_columns_and_cells() -> None:
    normal = build_figure(low_power=False)
    low = build_figure(low_power=True)

    assert low.grid.cols < normal.grid.cols
    assert low.cell_count < normal.cell_count
    # Mesma imagem interna nos dois modos: o rosto não muda de proporção.
    assert GRID_LOW_POWER.aspect == GRID_NORMAL.aspect


def test_ac002_switching_to_low_power_reduces_columns_and_frame_rate(
    qtbot: QtBot, face_harness: tuple[QQmlApplicationEngine, QObject, list[str]]
) -> None:
    _qml, root, _warnings = face_harness
    face = root.findChild(QObject, "face")
    assert face is not None
    qtbot.waitUntil(lambda: face.property("columnCount") == GRID_NORMAL.cols)
    normal_interval = face.property("frameIntervalMs")

    face.setProperty("lowPower", True)

    qtbot.waitUntil(lambda: face.property("columnCount") == GRID_LOW_POWER.cols)
    assert face.property("frameIntervalMs") > normal_interval
