"""Modo leve do rosto: menos quadros por segundo (AC002 de specs/features/neural-face)."""

from PySide6.QtCore import QObject
from PySide6.QtQml import QQmlApplicationEngine


def test_ac002_low_power_lowers_frame_rate(
    face_harness: tuple[QQmlApplicationEngine, QObject, list[str]],
) -> None:
    _qml, root, warnings = face_harness
    face = root.findChild(QObject, "face")
    assert face is not None
    normal_interval = face.property("frameIntervalMs")
    normal_bands = face.property("bandCount")

    face.setProperty("lowPower", True)

    assert face.property("frameIntervalMs") > normal_interval
    assert face.property("bandCount") < normal_bands
    assert warnings == []
