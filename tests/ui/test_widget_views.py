"""Telas de cada widget (QML) sobre o painel real, com dependências simuladas (F5-T11).

Os textos são lidos da árvore visual da janela (o que a pessoa vê), não só do Python.
Relógio, pomodoro e terminal usam dependências falsas; o editor usa `tmp_path`.
"""

import queue
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import QMetaObject, QObject, QUrl
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem, QQuickWindow  # noqa: F401  (registra os tipos visuais)
from pytestqt.qtbot import QtBot

from jarbas.config import ConfigStore
from jarbas.ui.widget_panel import WidgetPanelBridge
from jarbas.ui.widget_views import WidgetViewsBridge
from jarbas.widgets.calculator import CalculatorWidget
from jarbas.widgets.clock import ClockWidget
from jarbas.widgets.markdown_editor import MarkdownEditorWidget
from jarbas.widgets.panel import WidgetPanel
from jarbas.widgets.pomodoro import PomodoroSettings, PomodoroWidget
from jarbas.widgets.terminal import TerminalWidget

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


class MemoryPositions:
    def __init__(self) -> None:
        self._values: dict[str, tuple[float, float]] = {}

    def get(self, widget_id: str) -> tuple[float, float] | None:
        return self._values.get(widget_id)

    def set(self, widget_id: str, x: float, y: float) -> None:
        self._values[widget_id] = (x, y)


class MemorySteps:
    def __init__(self) -> None:
        self.rows: list[tuple[str, int, str]] = []

    def add(self, kind: str, duration_seconds: int, ended_at: str) -> None:
        self.rows.append((kind, duration_seconds, ended_at))


class FakeShell:
    """Processo simulado: ecoa cada linha recebida e não usa PowerShell de verdade."""

    def __init__(self) -> None:
        self.written: list[str] = []
        self._lines: queue.Queue[str | None] = queue.Queue()
        self._lines.put("Windows PowerShell (simulado)")

    def write(self, text: str) -> None:
        self.written.append(text)
        self._lines.put(f"PS> {text}")

    def read_lines(self) -> Iterator[str]:
        while True:
            line = self._lines.get()
            if line is None:
                return
            yield line

    def close(self) -> None:
        self._lines.put(None)


class Clock:
    def __init__(self, moment: datetime) -> None:
        self.moment = moment

    def __call__(self) -> datetime:
        return self.moment


@pytest.fixture
def mundo(qtbot: QtBot, qapp: Any, tmp_path: Path) -> Iterator[Any]:
    """Monta o painel com os cinco widgets e uma janela QML sobre ele."""
    clock = Clock(datetime(2026, 12, 10, 14, 5))
    pomodoro_clock = Clock(datetime(2026, 1, 1, 12, 0, tzinfo=UTC))
    steps = MemorySteps()
    spoken: list[str] = []
    shell = FakeShell()
    pasta = tmp_path / "notas"
    pasta.mkdir()
    store = ConfigStore(tmp_path / "dados")
    config = store.load()

    def guarda_pomodoro(ajuste: PomodoroSettings) -> None:
        config.pomodoro_focus_minutes = ajuste.focus_minutes
        config.pomodoro_short_break_minutes = ajuste.short_break_minutes
        config.pomodoro_long_break_minutes = ajuste.long_break_minutes
        config.pomodoro_focus_before_long_break = ajuste.focus_before_long_break
        store.save(config)

    widgets = [
        ClockWidget(clock),
        CalculatorWidget(),
        PomodoroWidget(steps, spoken.append, pomodoro_clock, PomodoroSettings()),
        MarkdownEditorWidget([pasta]),
        TerminalWidget([pasta], start_session=lambda _cwd: shell),
    ]
    panel = WidgetPanel(widgets, MemoryPositions())
    bridge = WidgetPanelBridge(panel)
    views = WidgetViewsBridge(panel, guarda_pomodoro)
    qml = QQmlApplicationEngine()
    qml.rootContext().setContextProperty("widgets", bridge)
    qml.rootContext().setContextProperty("widgetViews", views)
    qml.loadData(HARNESS_QML.encode("utf-8"), QUrl.fromLocalFile(str(QML_DIR / "harness.qml")))
    roots = qml.rootObjects()
    assert roots, "a tela do painel não carregou"
    root = roots[0]
    qtbot.waitUntil(lambda: _acha(root, "widgetPanel") is not None, timeout=3000)

    yield {
        "panel": panel,
        "root": root,
        "views": views,
        "clock": clock,
        "pomodoro_clock": pomodoro_clock,
        "steps": steps,
        "spoken": spoken,
        "shell": shell,
        "pasta": pasta,
        "store": store,
    }
    panel.close_all()
    qml.deleteLater()


def _itens(item: QObject) -> Iterator[QObject]:
    yield item
    for filho in item.childItems():  # type: ignore[attr-defined]
        yield from _itens(filho)


def _acha(root: QObject, nome: str) -> QObject | None:
    """Procura um item visual pelo objectName, descendo pela árvore que a tela desenha."""
    for item in _itens(root.property("contentItem")):
        if item.objectName() == nome:
            return item
    return None


def _texto(root: QObject, nome: str) -> str:
    item = _acha(root, nome)
    assert item is not None, f"item {nome!r} não apareceu na tela"
    return str(item.property("text"))


def _clica(root: QObject, nome: str) -> None:
    item = _acha(root, nome)
    assert item is not None, f"botão {nome!r} não apareceu na tela"
    QMetaObject.invokeMethod(item, "click")


def _digita_e_envia(root: QObject, nome: str, texto: str) -> None:
    """Digita no campo e aperta Enter (o sinal `accepted` do campo)."""
    item = _acha(root, nome)
    assert item is not None, f"campo {nome!r} não apareceu na tela"
    item.setProperty("text", texto)
    QMetaObject.invokeMethod(item, "accepted")


def _abre(mundo: dict[str, Any], widget_id: str) -> None:
    mundo["panel"].open(widget_id)


def test_relogio_mostra_a_hora_e_a_data_certas(qtbot: QtBot, mundo: dict[str, Any]) -> None:
    _abre(mundo, "relogio")
    root = mundo["root"]

    qtbot.waitUntil(lambda: _texto(root, "clockTime") == "14:05", timeout=3000)
    assert "10 de dezembro" in _texto(root, "clockDate")


def test_calculadora_enter_mostra_resultado(qtbot: QtBot, mundo: dict[str, Any]) -> None:
    _abre(mundo, "calculadora")
    root = mundo["root"]

    _digita_e_envia(root, "calcInput", "2+3*4")

    qtbot.waitUntil(lambda: _texto(root, "calcResult") == "14", timeout=3000)
    assert _texto(root, "calcError") == ""


def test_calculadora_expressao_maliciosa_mostra_erro(qtbot: QtBot, mundo: dict[str, Any]) -> None:
    _abre(mundo, "calculadora")
    root = mundo["root"]

    _digita_e_envia(root, "calcInput", "__import__('os').system('echo x')")

    qtbot.waitUntil(lambda: _texto(root, "calcError") != "", timeout=3000)
    assert _texto(root, "calcError") == "Expressão incompleta ou inválida."
    assert _texto(root, "calcResult") == ""


def test_pomodoro_troca_de_etapa_na_tela_e_fala(qtbot: QtBot, mundo: dict[str, Any]) -> None:
    _abre(mundo, "pomodoro")
    root = mundo["root"]
    assert _texto(root, "pomodoroStep") == "Foco"
    assert _texto(root, "pomodoroTime") == "25:00"

    _clica(root, "pomodoroStart")
    mundo["pomodoro_clock"].moment += timedelta(minutes=25)

    qtbot.waitUntil(lambda: _texto(root, "pomodoroStep") == "Pausa curta", timeout=3000)
    assert mundo["steps"].rows[0][0] == "foco"
    assert mundo["spoken"] == ["Foco concluído. Hora de uma pausa curta."]


def test_pomodoro_pausar_e_retomar_pelos_botoes(qtbot: QtBot, mundo: dict[str, Any]) -> None:
    _abre(mundo, "pomodoro")
    root = mundo["root"]
    _clica(root, "pomodoroStart")
    qtbot.waitUntil(lambda: _acha(root, "pomodoroPause").property("enabled"), timeout=3000)
    mundo["pomodoro_clock"].moment += timedelta(minutes=1)

    _clica(root, "pomodoroPause")
    qtbot.waitUntil(lambda: _acha(root, "pomodoroResume").property("enabled"), timeout=3000)
    assert not _acha(root, "pomodoroStart").property("enabled")

    _clica(root, "pomodoroResume")
    qtbot.waitUntil(lambda: _acha(root, "pomodoroPause").property("enabled"), timeout=3000)


def test_editor_abre_edita_e_salva_em_pasta_permitida(qtbot: QtBot, mundo: dict[str, Any]) -> None:
    _abre(mundo, "editor-markdown")
    root = mundo["root"]
    arquivo = mundo["pasta"] / "nota.md"
    arquivo.write_text("# Título\n\ntexto **forte**\n", encoding="utf-8")

    _acha(root, "editorPath").setProperty("text", str(arquivo))
    _clica(root, "editorOpen")

    qtbot.waitUntil(lambda: "<h1>Título</h1>" in _texto(root, "editorPreview"), timeout=3000)
    assert "<b>forte</b>" in _texto(root, "editorPreview")

    mundo["views"].viewFor("editor-markdown").edit("# Novo\n")
    _clica(root, "editorSave")

    assert arquivo.read_text(encoding="utf-8") == "# Novo\n"


def test_editor_recusa_arquivo_fora_das_pastas_permitidas(
    qtbot: QtBot, mundo: dict[str, Any], tmp_path: Path
) -> None:
    _abre(mundo, "editor-markdown")
    root = mundo["root"]
    fora = tmp_path / "fora.md"
    fora.write_text("segredo", encoding="utf-8")

    _acha(root, "editorPath").setProperty("text", str(fora))
    _clica(root, "editorOpen")

    qtbot.waitUntil(lambda: _texto(root, "editorError") != "", timeout=3000)
    assert _texto(root, "editorError") == "Esta pasta não está entre as que posso acessar."


def test_terminal_recebe_a_linha_digitada_e_mostra_a_saida(
    qtbot: QtBot, mundo: dict[str, Any]
) -> None:
    _abre(mundo, "terminal")
    root = mundo["root"]
    qtbot.waitUntil(lambda: "Windows PowerShell" in _texto(root, "terminalOutput"), timeout=3000)

    _digita_e_envia(root, "terminalInput", "Get-Date")

    assert mundo["shell"].written == ["Get-Date"]
    qtbot.waitUntil(lambda: "PS> Get-Date" in _texto(root, "terminalOutput"), timeout=3000)


def test_tempos_editados_na_tela_sao_gravados_no_config(
    qtbot: QtBot, mundo: dict[str, Any]
) -> None:
    _abre(mundo, "pomodoro")
    root = mundo["root"]
    _acha(root, "pomodoroFocus").setProperty("text", "10")
    _clica(root, "pomodoroSaveSettings")

    qtbot.waitUntil(lambda: _texto(root, "pomodoroTime") == "10:00", timeout=3000)
    assert mundo["store"].load().pomodoro_focus_minutes == 10
    assert _texto(root, "pomodoroSettingsError") == ""


def test_tempo_invalido_na_tela_mostra_aviso_e_mantem_o_anterior(
    qtbot: QtBot, mundo: dict[str, Any]
) -> None:
    _abre(mundo, "pomodoro")
    root = mundo["root"]
    _acha(root, "pomodoroFocus").setProperty("text", "0")
    _clica(root, "pomodoroSaveSettings")

    qtbot.waitUntil(lambda: _texto(root, "pomodoroSettingsError") != "", timeout=3000)
    assert _texto(root, "pomodoroSettingsError") == "Foco (minutos): use um número maior que zero."
    assert mundo["store"].load().pomodoro_focus_minutes == 25
    assert _texto(root, "pomodoroTime") == "25:00"


def test_abrir_outro_widget_nao_apaga_o_que_foi_digitado(
    qtbot: QtBot, mundo: dict[str, Any]
) -> None:
    _abre(mundo, "editor-markdown")
    root = mundo["root"]
    qtbot.waitUntil(lambda: _acha(root, "editorPath") is not None, timeout=3000)
    _acha(root, "editorPath").setProperty("text", "notas.md")  # type: ignore[union-attr]

    _abre(mundo, "calculadora")
    qtbot.waitUntil(lambda: _acha(root, "calcInput") is not None, timeout=3000)

    assert _texto(root, "editorPath") == "notas.md"


def test_fechar_e_reabrir_o_widget_recarrega_a_tela(qtbot: QtBot, mundo: dict[str, Any]) -> None:
    _abre(mundo, "calculadora")
    root = mundo["root"]
    qtbot.waitUntil(lambda: _acha(root, "calcInput") is not None, timeout=3000)

    mundo["panel"].close("calculadora")
    qtbot.waitUntil(lambda: _acha(root, "calcInput") is None, timeout=3000)
    _abre(mundo, "calculadora")
    qtbot.waitUntil(lambda: _acha(root, "calcInput") is not None, timeout=3000)


def test_mudar_tempos_com_pomodoro_rodando_nao_grava_a_configuracao(
    mundo: dict[str, Any],
) -> None:
    pomodoro = mundo["views"].viewFor("pomodoro")
    pomodoro._widget.start()

    pomodoro.saveSettings("50", "5", "15", "4")

    assert "Pare o pomodoro" in pomodoro.settingsError
    assert mundo["store"].load().pomodoro_focus_minutes == 25
