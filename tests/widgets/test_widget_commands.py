import asyncio
from typing import Any

import pytest

from jarbas.tools.basic import build_basic_tools
from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.widgets import build_widget_tools
from jarbas.voice.commands import REFUSAL, ToEngine, VoiceRouter
from jarbas.widgets.base import Widget
from jarbas.widgets.panel import WidgetPanel


class FakeWidget(Widget):
    def __init__(self, widget_id: str, title: str) -> None:
        self.widget_id = widget_id
        self.title = title


class MemoryPositions:
    def __init__(self) -> None:
        self._data: dict[str, tuple[float, float]] = {}

    def get(self, widget_id: str) -> tuple[float, float] | None:
        return self._data.get(widget_id)

    def set(self, widget_id: str, x: float, y: float) -> None:
        self._data[widget_id] = (x, y)


def _setup() -> tuple[WidgetPanel, VoiceRouter]:
    panel = WidgetPanel(
        [
            FakeWidget("relogio", "Relógio"),
            FakeWidget("calculadora", "Calculadora"),
            FakeWidget("pomodoro", "Pomodoro"),
            FakeWidget("editor-markdown", "Editor Markdown"),
            FakeWidget("terminal", "Terminal"),
        ],
        MemoryPositions(),
    )
    registry = build_basic_tools(ToolRegistry(), apps={})
    registry = build_widget_tools(registry, panel)
    return panel, VoiceRouter(registry)


def _route(router: VoiceRouter, text: str) -> Any:
    return asyncio.run(router.route(text))


@pytest.mark.parametrize(
    ("phrase", "widget"),
    [
        ("abra o pomodoro", "pomodoro"),
        ("abre o relógio", "relogio"),
        ("abre o calculadora", "calculadora"),
    ],
)
def test_frase_abre_widget_sem_motor(phrase: str, widget: str) -> None:
    panel, router = _setup()

    reply = _route(router, phrase)

    assert not isinstance(reply, ToEngine)
    assert panel.is_open(widget)


def test_frase_fecha_um_widget_aberto() -> None:
    panel, router = _setup()
    panel.open("pomodoro")

    _route(router, "fecha o pomodoro")

    assert not panel.is_open("pomodoro")


def test_feche_todos_os_widgets_fecha_todos() -> None:
    panel, router = _setup()
    panel.open("relogio")
    panel.open("calculadora")

    _route(router, "feche todos os widgets")

    assert panel.open_ids() == []


def test_voz_nao_abre_o_terminal_por_ferramenta() -> None:
    panel, router = _setup()

    reply = _route(router, "abre o terminal")

    # "abre o terminal" não bate com a lista de abertura: cai em open_app, sem app permitido.
    assert reply.spoken == REFUSAL
    assert not panel.is_open("terminal")


def test_ferramenta_de_abrir_recusa_terminal_e_nome_desconhecido() -> None:
    panel, _ = _setup()
    registry = build_widget_tools(ToolRegistry(), panel)

    with pytest.raises(ToolError, match="não permitido"):
        registry.call("open_widget", {"name": "terminal"})
    with pytest.raises(ToolError, match="não permitido"):
        registry.call("open_widget", {"name": "xyz"})


def test_registro_expoe_as_tres_ferramentas_de_painel() -> None:
    panel, _ = _setup()
    registry = build_widget_tools(ToolRegistry(), panel)

    nomes = {spec.name for spec in registry.specs()}

    assert nomes == {"open_widget", "close_widget", "close_all_widgets"}


def test_fechar_terminal_por_voz_e_permitido() -> None:
    panel, router = _setup()
    panel.open("terminal")

    _route(router, "fecha o terminal")

    assert not panel.is_open("terminal")
