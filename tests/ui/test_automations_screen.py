"""Tela de automações em QML, carregada pelo `Main.qml` como no app (F6-T07).

O controlador é o real, com banco em `tmp_path` e motor falso.
"""

import sqlite3
from pathlib import Path
from typing import Any

from PySide6.QtCore import QMetaObject, QObject, QUrl
from PySide6.QtQml import QQmlApplicationEngine
from pytestqt.qtbot import QtBot

from jarbas.app import build_automations
from jarbas.engines.fake import FakeEngine
from jarbas.engines.router import EngineRouter
from jarbas.storage.db import Database
from jarbas.tools.registry import ToolRegistry
from jarbas.ui.chat import ChatController
from jarbas.voice.capture import VoiceCapture

QML_MAIN = Path(__file__).resolve().parents[2] / "src" / "jarbas" / "ui" / "qml" / "Main.qml"


def _load(tmp_path: Path) -> tuple[QQmlApplicationEngine, QObject, Any, sqlite3.Connection]:
    db = Database(tmp_path / "jarbas.sqlite3")
    conn = db.connect()
    db.upgrade(conn)
    _, controller = build_automations(
        conn, ToolRegistry(), EngineRouter(primary=FakeEngine(), fallback=None), env={}
    )
    qml = QQmlApplicationEngine()
    warnings: list[str] = []
    qml.warnings.connect(lambda items: warnings.extend(str(w) for w in items))
    qml.rootContext().setContextProperty("chat", ChatController(FakeEngine(script=[])))
    qml.rootContext().setContextProperty("voice", VoiceCapture())
    qml.rootContext().setContextProperty("wake", None)
    qml.rootContext().setContextProperty("automations", controller)
    qml.load(QUrl.fromLocalFile(str(QML_MAIN)))
    root = qml.rootObjects()[0]
    return qml, root, controller, conn


def _find_item(item: Any, name: str) -> Any:
    """Busca pela árvore visual: os itens de lista não são filhos QObject da raiz."""
    if item.objectName() == name:
        return item
    for child in item.childItems():
        found = _find_item(child, name)
        if found is not None:
            return found
    return None


def _click(qtbot: QtBot, root: QObject, name: str) -> None:
    popup = root.findChild(QObject, "automationsPopup")
    assert popup is not None
    content = popup.property("contentItem")
    # Os itens da lista são criados pela tela depois da mudança: espera aparecerem.
    qtbot.waitUntil(lambda: _find_item(content, name) is not None, timeout=2000)
    QMetaObject.invokeMethod(_find_item(content, name), "click")
    qtbot.wait(50)  # deixa a tela reler a lista depois do clique


def test_criar_aprovar_pausar_e_ver_log_pela_tela(qtbot: QtBot, qapp: Any, tmp_path: Path) -> None:
    qml, root, controller, conn = _load(tmp_path)
    assert root.findChild(QObject, "automationsButton") is not None
    popup = root.findChild(QObject, "automationsPopup")
    assert popup is not None
    popup.setProperty("visible", True)

    root.findChild(QObject, "nameField").setProperty("text", "Resumo")  # type: ignore[union-attr]
    root.findChild(QObject, "promptField").setProperty("text", "Resuma o dia.")  # type: ignore[union-attr]
    root.findChild(QObject, "timesField").setProperty("text", "09:00, 18:00")  # type: ignore[union-attr]
    _click(qtbot, root, "createButton")

    lista = controller.automations()
    assert [(a["name"], a["status"]) for a in lista] == [("Resumo", "Aguardando aprovação")]
    assert root.findChild(QObject, "nameField").property("text") == ""  # type: ignore[union-attr]

    _click(qtbot, root, "approveButton")
    assert controller.automations()[0]["status"] == "Ativa"

    _click(qtbot, root, "toggleButton")
    assert controller.automations()[0]["status"] == "Pausada"

    _click(qtbot, root, "logButton")
    assert popup.property("logId") == lista[0]["id"]
    conn.close()


def test_agenda_invalida_mostra_a_mensagem_na_tela(qtbot: QtBot, qapp: Any, tmp_path: Path) -> None:
    qml, root, controller, conn = _load(tmp_path)
    root.findChild(QObject, "automationsPopup").setProperty("visible", True)  # type: ignore[union-attr]
    root.findChild(QObject, "nameField").setProperty("text", "A")  # type: ignore[union-attr]
    root.findChild(QObject, "promptField").setProperty("text", "Oi.")  # type: ignore[union-attr]
    root.findChild(QObject, "timesField").setProperty("text", "10:00, 11:00, 12:00, 13:00")  # type: ignore[union-attr]

    _click(qtbot, root, "createButton")

    assert controller.automations() == []
    assert "1 a 3 horários" in controller.message
    assert root.findChild(QObject, "nameField").property("text") == "A"  # form mantido  # type: ignore[union-attr]
    conn.close()
