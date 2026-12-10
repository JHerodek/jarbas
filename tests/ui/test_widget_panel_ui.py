"""Tela do painel de widgets (QML) com o painel real e um banco em tmp_path (F5-T10)."""

import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import Q_ARG, QMetaObject, QObject, QUrl
from PySide6.QtQml import QQmlApplicationEngine
from pytestqt.qtbot import QtBot

from jarbas.storage.db import Database
from jarbas.ui.dispatch import UiDispatcher  # noqa: F401  (mantém a ordem de importação do app)
from jarbas.ui.widget_panel import WidgetPanelBridge
from jarbas.ui.widget_views import WidgetViewsBridge
from jarbas.widgets.assembly import build_widget_panel
from jarbas.widgets.panel import WidgetPanel

QML_DIR = Path(__file__).resolve().parents[2] / "src" / "jarbas" / "ui" / "qml"

HARNESS_QML = """
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window {
    width: 480
    height: 640
    visible: true

    WidgetPanel {
        anchors.fill: parent
        anchors.margins: 12
        bridge: widgets
        views: widgetViews
    }
}
"""


class FakeSpeaker:
    async def say(self, text: str, voice: str | None = None) -> None:
        return None


def _banco(path: Path) -> sqlite3.Connection:
    db = Database(path / "jarbas.sqlite3")
    conn = db.connect()
    db.upgrade(conn)
    return conn


@pytest.fixture
def montar(qtbot: QtBot, tmp_path: Path) -> Iterator[Any]:
    """Devolve uma função que monta a tela sobre um painel do banco dado."""
    engines: list[QQmlApplicationEngine] = []

    def monta(conn: sqlite3.Connection) -> tuple[WidgetPanel, QObject, QObject]:
        panel = build_widget_panel([tmp_path], conn, FakeSpeaker())  # type: ignore[arg-type]
        bridge = WidgetPanelBridge(panel)
        qml = QQmlApplicationEngine()
        qml.rootContext().setContextProperty("widgets", bridge)
        views = WidgetViewsBridge(panel)
        views.setParent(qml)  # vive enquanto a janela existir
        qml.rootContext().setContextProperty("widgetViews", views)
        qml.loadData(HARNESS_QML.encode("utf-8"), QUrl.fromLocalFile(str(QML_DIR / "harness.qml")))
        roots = qml.rootObjects()
        assert roots, "a tela do painel não carregou"
        engines.append(qml)
        qtbot.waitUntil(
            lambda: roots[0].findChild(QObject, "widgetPanel") is not None, timeout=3000
        )
        return panel, roots[0], bridge

    yield monta
    for qml in engines:
        qml.deleteLater()


def _painel_qml(root: QObject) -> QObject:
    painel = root.findChild(QObject, "widgetPanel")
    assert painel is not None, "o WidgetPanel não apareceu na tela"
    return painel


def _abre(root: QObject, widget_id: str) -> None:
    """Dispara a mesma função que o botão da lista chama."""
    QMetaObject.invokeMethod(_painel_qml(root), "openWidget", Q_ARG(str, widget_id))


def _fecha(root: QObject, widget_id: str) -> None:
    """Dispara a mesma função que o botão × do cartão chama."""
    QMetaObject.invokeMethod(_painel_qml(root), "closeWidget", Q_ARG(str, widget_id))


def _fecha_todos(root: QObject) -> None:
    botao = root.findChild(QObject, "closeAllButton")
    assert botao is not None
    QMetaObject.invokeMethod(botao, "click")


def test_abrir_e_fechar_pela_tela_muda_o_painel(
    qtbot: QtBot, qapp: Any, montar: Any, tmp_path: Path
) -> None:
    panel, root, _ = montar(_banco(tmp_path))

    _abre(root, "pomodoro")
    assert panel.is_open("pomodoro")

    _fecha(root, "pomodoro")
    assert not panel.is_open("pomodoro")


def test_arrastar_grava_posicao_e_um_painel_novo_restaura(
    qtbot: QtBot, qapp: Any, montar: Any, tmp_path: Path
) -> None:
    conn = _banco(tmp_path)
    panel, root, _ = montar(conn)
    _abre(root, "relogio")

    # Soltar o cartão chama `moveTo`, que grava a posição pelo painel.
    QMetaObject.invokeMethod(
        _painel_qml(root),
        "moveTo",
        Q_ARG(str, "relogio"),
        Q_ARG(float, 0.2),
        Q_ARG(float, 0.3),
    )
    assert panel.position("relogio") == pytest.approx((0.2, 0.3))

    novo_painel, _, _ = montar(conn)
    assert novo_painel.position("relogio") == pytest.approx((0.2, 0.3))


def test_posicao_fora_da_area_fica_dentro_da_area(
    qtbot: QtBot, qapp: Any, montar: Any, tmp_path: Path
) -> None:
    panel, root, _ = montar(_banco(tmp_path))
    _abre(root, "pomodoro")
    area = root.findChild(QObject, "widgetArea")
    assert area is not None
    # O painel só ajusta a posição depois que a tela informa o tamanho da área.
    qtbot.waitUntil(
        lambda: area.property("width") > 0 and area.property("height") > 0, timeout=3000
    )

    QMetaObject.invokeMethod(
        _painel_qml(root),
        "moveTo",
        Q_ARG(str, "pomodoro"),
        Q_ARG(float, 0.99),
        Q_ARG(float, 0.99),
    )
    x, y = panel.position("pomodoro")
    assert 0.0 <= x <= 1.0
    assert 0.0 <= y <= 1.0
    assert x < 0.99 or y < 0.99


def test_fechar_todos_pela_tela(qtbot: QtBot, qapp: Any, montar: Any, tmp_path: Path) -> None:
    panel, root, _ = montar(_banco(tmp_path))
    _abre(root, "relogio")
    _abre(root, "calculadora")

    _fecha_todos(root)

    assert panel.open_ids() == []
