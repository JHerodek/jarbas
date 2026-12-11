"""Procurar um termo num documento do Word, Excel ou PowerPoint online (F8-T05).

O documento precisa estar aberto no navegador. A ferramenta acha a janela pelo título (o
nome do app, seguido do navegador), foca, aperta Ctrl+F e digita o termo. Sem essa janela,
diz que não encontrou o documento. Não pede confirmação: a tabela da spec marca "Não".
"""

import re

from jarbas.tools.input import MAX_TEXT_LENGTH, InputBackend, InputGuard, run_guarded
from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.windows_ui import UiBackend, WindowInfo

OFFICE_APPS = ("Word", "Excel", "PowerPoint")
# Final do título de janela de navegador; o Office online aparece como "<doc> - Word - <navegador>".
BROWSER_SUFFIXES = (
    " - Google Chrome",
    " - Microsoft Edge",
    " - Mozilla Firefox",
    " - Brave",
    " - Opera",
)
NOT_FOUND_MESSAGE = "Não encontrei um documento do Office aberto no navegador."


def is_office_online_title(title: str) -> bool:
    """Verdadeiro se o título é de Word, Excel ou PowerPoint aberto num navegador."""
    if not title.endswith(BROWSER_SUFFIXES):
        return False
    return any(re.search(rf"\b{app}\b", title) for app in OFFICE_APPS)


def _office_window(ui: UiBackend) -> WindowInfo | None:
    for window in ui.windows():
        if is_office_online_title(window.title):
            return window
    return None


def build_office_tools(
    registry: ToolRegistry,
    ui: UiBackend,
    device: InputBackend,
    guard: InputGuard | None = None,
) -> ToolRegistry:
    """Registra `office_online_find`."""
    state = guard if guard is not None else InputGuard()

    def office_online_find(term: str) -> str:
        """Procura um termo no documento do Word, Excel ou PowerPoint online aberto no navegador."""
        text = term.strip()
        if not text:
            raise ToolError("diga o termo a procurar")
        if len(text) > MAX_TEXT_LENGTH:
            raise ToolError(f"termo longo demais: o limite é {MAX_TEXT_LENGTH} caracteres")
        window = _office_window(ui)
        if window is None:
            raise ToolError(NOT_FOUND_MESSAGE)
        ui.focus(window)
        run_guarded(state, lambda: device.hotkey(("ctrl", "f")))
        run_guarded(state, lambda: device.write(text))
        return "Procurei o termo no documento aberto no navegador."

    registry.add(
        office_online_find,
        "Procura um termo no documento do Word, Excel ou PowerPoint online aberto no navegador.",
    )
    return registry
