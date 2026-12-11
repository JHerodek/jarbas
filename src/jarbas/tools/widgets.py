"""Ferramentas de painel: abrir, fechar e fechar todos os widgets (specs/widgets/panel/spec.md).

Lista fechada. Por voz e pelos motores só abrem relógio, calculadora e pomodoro. O terminal e
o editor Markdown não são abertos por ferramenta: o terminal nunca é alcançado por ferramenta
(F5-T07), e o editor precisa de um arquivo. Fechar aceita qualquer widget do painel.
"""

from collections.abc import Callable
from typing import Any, Protocol

from jarbas.tools.registry import ToolError, ToolRegistry

OPENABLE = ("relogio", "calculadora", "pomodoro")
CLOSABLE = ("relogio", "calculadora", "pomodoro", "editor-markdown", "terminal")


class WidgetControl(Protocol):
    """O que as ferramentas precisam do painel. O painel real vem de `jarbas.widgets.panel`."""

    def open(self, widget_id: str) -> None: ...

    def close(self, widget_id: str) -> None: ...

    def close_all(self) -> None: ...

    def is_open(self, widget_id: str) -> bool: ...


def _direct(fn: Callable[..., Any], *args: Any) -> Any:
    return fn(*args)


def build_widget_tools(
    registry: ToolRegistry,
    panel: WidgetControl,
    run_on_ui: Callable[..., Any] = _direct,
) -> ToolRegistry:
    """Registra `open_widget`, `close_widget` e `close_all_widgets` no registro informado.

    `run_on_ui` executa a mudança no painel na thread da interface (ver `jarbas.ui.dispatch`):
    o painel é Qt, e a ferramenta pode ser chamada de outra thread por um motor.
    """

    def _open(name: str) -> None:
        try:
            panel.open(name)
        except KeyError:
            raise ToolError(f"widget não cadastrado: {name}") from None
        if not panel.is_open(name):
            raise ToolError(f"widget não abriu: {name}")

    def open_widget(name: str) -> str:
        """Abre um widget do painel pelo nome: relogio, calculadora ou pomodoro."""
        if name not in OPENABLE:
            raise ToolError(f"widget não permitido: {name}")
        run_on_ui(_open, name)
        return f"{name} aberto."

    def close_widget(name: str) -> str:
        """Fecha um widget do painel pelo nome."""
        if name not in CLOSABLE:
            raise ToolError(f"widget não permitido: {name}")
        run_on_ui(panel.close, name)
        return f"{name} fechado."

    def close_all_widgets() -> str:
        """Fecha todos os widgets do painel."""
        run_on_ui(panel.close_all)
        return "Widgets fechados."

    registry.add(
        open_widget,
        "Abre um widget do painel: relogio, calculadora ou pomodoro.",
        params={"name": "relogio, calculadora ou pomodoro"},
    )
    registry.add(
        close_widget,
        "Fecha um widget do painel pelo nome.",
        params={"name": "relogio, calculadora, pomodoro, editor-markdown ou terminal"},
    )
    registry.add(close_all_widgets, "Fecha todos os widgets do painel.")
    return registry
