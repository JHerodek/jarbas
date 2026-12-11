"""Camada de janelas pela acessibilidade do Windows (UI Automation) e `click_element`.

Achar janela pelo título, focar, achar elemento por nome ou papel, ler texto e clicar. O
acesso ao sistema fica atrás de `UiBackend`: os testes usam uma árvore simulada e nunca
abrem janela real. O backend padrão usa o pywinauto e só funciona no Windows.

Nunca clica em outro lugar: se o elemento não é achado, ou acha mais de um, a ferramenta diz
o nome procurado e para.
"""

import importlib
import time
from dataclasses import dataclass
from typing import Any, Protocol

from jarbas.tools.desktop_open import fold_text
from jarbas.tools.registry import ToolError, ToolRegistry


@dataclass(frozen=True)
class WindowInfo:
    handle: int
    title: str


@dataclass(frozen=True)
class UiElement:
    handle: int
    name: str
    role: str
    text: str = ""


class UiBackend(Protocol):
    def windows(self) -> list[WindowInfo]: ...

    def focus_window(self, handle: int) -> None: ...

    def elements(self, window: int) -> list[UiElement]: ...

    def focus_element(self, handle: int) -> None: ...

    def invoke_element(self, handle: int) -> None: ...

    def pause(self, seconds: float) -> None: ...


def find_window(ui: UiBackend, title: str) -> WindowInfo | None:
    """Primeira janela cujo título contém o texto, sem diferença de acento nem caixa."""
    wanted = fold_text(title)
    if not wanted:
        return None
    for window in ui.windows():
        if wanted in fold_text(window.title):
            return window
    return None


def find_elements(elements: list[UiElement], name: str, role: str | None = None) -> list[UiElement]:
    """Elementos cujo nome contém o texto (e, se pedido, com o papel dado)."""
    wanted = fold_text(name)
    return [
        element
        for element in elements
        if wanted in fold_text(element.name) and (role is None or element.role == role)
    ]


def require_window(ui: UiBackend, title: str) -> WindowInfo:
    window = find_window(ui, title)
    if window is None:
        raise ToolError(f"janela não encontrada: {title}")
    return window


def require_one_element(elements: list[UiElement], name: str) -> UiElement:
    """Um elemento exato, ou erro; nunca escolhe no chute."""
    matches = find_elements(elements, name)
    if not matches:
        raise ToolError(f"elemento não encontrado: {name}")
    if len(matches) > 1:
        raise ToolError(f"mais de um elemento com o nome {name}; diga o nome completo")
    return matches[0]


def build_windows_ui_tools(registry: ToolRegistry, ui: UiBackend | None = None) -> ToolRegistry:
    """Registra `click_element` (pede confirmação na tela)."""
    backend: UiBackend = ui if ui is not None else PywinautoBackend()

    def click_element(window: str, name: str) -> str:
        """Clica num botão ou campo achado pelo nome numa janela aberta, pelo título."""
        target = require_window(backend, window)
        backend.focus_window(target.handle)
        element = require_one_element(backend.elements(target.handle), name)
        backend.invoke_element(element.handle)
        return f"cliquei em {element.name}"

    registry.add(
        click_element,
        "Clica num botão ou campo achado pelo nome numa janela, pelo título da janela.",
        params={
            "window": "Parte do título da janela, ex.: Bloco de Notas",
            "name": "Texto do botão ou campo, ex.: Salvar",
        },
        confirms=True,
    )
    return registry


class PywinautoBackend:
    """Acessibilidade do Windows pelo pywinauto, carregado na primeira ação.

    Não testado neste sistema: a checagem é a F8-T11 no Windows real.
    """

    def __init__(self) -> None:
        self._wrappers: dict[int, Any] = {}

    def _desktop(self) -> Any:
        try:
            module = importlib.import_module("pywinauto")
        except Exception as exc:
            raise ToolError("acessibilidade do Windows indisponível neste sistema") from exc
        return module.Desktop(backend="uia")

    def _remember(self, wrapper: Any) -> int:
        handle = int(wrapper.handle)
        self._wrappers[handle] = wrapper
        return handle

    def _wrapper(self, handle: int) -> Any:
        wrapper = self._wrappers.get(handle)
        if wrapper is None:
            raise ToolError("elemento não está mais disponível")
        return wrapper

    def windows(self) -> list[WindowInfo]:
        return [
            WindowInfo(handle=self._remember(w), title=str(w.window_text()))
            for w in self._desktop().windows()
        ]

    def focus_window(self, handle: int) -> None:
        self._wrapper(handle).set_focus()

    def elements(self, window: int) -> list[UiElement]:
        found: list[UiElement] = []
        for child in self._wrapper(window).descendants():
            info = child.element_info
            found.append(
                UiElement(
                    handle=self._remember(child),
                    name=str(info.name or ""),
                    role=str(info.control_type or ""),
                    text=str(child.window_text() or ""),
                )
            )
        return found

    def focus_element(self, handle: int) -> None:
        self._wrapper(handle).set_focus()

    def invoke_element(self, handle: int) -> None:
        self._wrapper(handle).click_input()

    def pause(self, seconds: float) -> None:
        time.sleep(seconds)
