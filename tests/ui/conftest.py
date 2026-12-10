"""Fixtures da tela do rosto: uma janela mínima que usa NeuralFace.qml de src/."""

import asyncio
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import qasync
from PySide6.QtCore import QObject, QUrl
from PySide6.QtQml import QQmlApplicationEngine
from pytestqt.qtbot import QtBot

QML_DIR = Path(__file__).resolve().parents[2] / "src" / "jarbas" / "ui" / "qml"

HARNESS_QML = """
import QtQuick
import QtQuick.Window

Window {
    width: 320
    height: 320
    visible: true

    NeuralFace {
        objectName: "face"
        anchors.fill: parent
    }
}
"""


@pytest.fixture
def face_harness(qtbot: QtBot) -> Iterator[tuple[QQmlApplicationEngine, QObject, list[str]]]:
    """Carrega a janela de teste; devolve o motor QML, a janela e os avisos do QML."""
    import jarbas.ui.face.item  # noqa: F401  (registra NeuralFaceItem em Jarbas.Face)

    qml = QQmlApplicationEngine()
    warnings: list[str] = []
    qml.warnings.connect(lambda items: warnings.extend(str(w) for w in items))
    qml.loadData(HARNESS_QML.encode("utf-8"), QUrl.fromLocalFile(str(QML_DIR / "harness.qml")))
    roots = qml.rootObjects()
    assert roots, "a janela de teste do rosto não carregou"
    yield qml, roots[0], warnings
    qml.deleteLater()


@pytest.fixture
def loop(qapp: Any) -> Iterator[qasync.QEventLoop]:
    """Loop asyncio integrado ao Qt, para rodar o envio do chat nos testes."""
    loop = qasync.QEventLoop(qapp)
    asyncio.set_event_loop(loop)
    yield loop
    asyncio.set_event_loop(None)
    loop.close()
