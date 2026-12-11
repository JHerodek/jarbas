"""Base de automação de janelas pela acessibilidade do Windows (UI Automation), F8-T05.

Camada fina: achar janela pelo título, focar, achar elemento por nome e papel, digitar numa
busca, listar resultados e clicar num elemento pelo nome (`click_element`, pede confirmação).
Nunca clica em outro lugar: se o elemento não existe, a ação para e diz o nome procurado.

O acesso ao sistema fica atrás de `UiBackend`. A implementação real usa pywinauto (importado
sob demanda, só no Windows); os testes usam uma árvore simulada.
"""

from dataclasses import dataclass, field
from typing import Any, Protocol

from jarbas.tools.contacts import match_names
from jarbas.tools.input import InputGuard, run_guarded
from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.text import fold

MAX_RESULTS = 20


@dataclass(frozen=True)
class WindowInfo:
    """Uma janela de nível superior: título e o objeto nativo (só o backend usa)."""

    title: str
    native: Any = field(default=None, compare=False, repr=False)


@dataclass(frozen=True)
class UiElement:
    """Um elemento da árvore de acessibilidade: nome, papel (ex.: Button, Edit) e objeto nativo."""

    name: str
    role: str
    native: Any = field(default=None, compare=False, repr=False)


class UiBackend(Protocol):
    """Acesso mínimo ao UI Automation. Os testes usam uma versão simulada."""

    def windows(self) -> list[WindowInfo]:
        """Janelas visíveis com título."""
        ...

    def focus(self, window: WindowInfo) -> None:
        """Traz a janela para a frente e dá o foco a ela."""
        ...

    def elements(self, window: WindowInfo) -> list[UiElement]:
        """Todos os elementos descendentes da janela."""
        ...

    def invoke(self, element: UiElement) -> None:
        """Aciona o elemento (equivale a clicar nele)."""
        ...

    def set_text(self, element: UiElement, text: str) -> None:
        """Substitui o texto de um campo de edição."""
        ...

    def read_text(self, element: UiElement) -> str:
        """Texto atual do elemento (ex.: o rascunho num campo de mensagem)."""
        ...

    def selected(self, window: WindowInfo) -> UiElement | None:
        """Item selecionado na janela (ex.: o chat aberto), ou None."""
        ...


def find_window(backend: UiBackend, title_part: str) -> WindowInfo:
    """Primeira janela cujo título contém o texto dado, sem diferenciar acento nem maiúscula."""
    needle = fold(title_part.strip())
    if not needle:
        raise ToolError("diga parte do título da janela")
    for window in backend.windows():
        if needle in fold(window.title):
            return window
    raise ToolError(f"janela não encontrada: {title_part}")


def find_element(
    backend: UiBackend, window: WindowInfo, name: str, role: str | None = None
) -> UiElement:
    """Elemento cujo nome é igual ao procurado (ou o contém, se não houver igual)."""
    needle = fold(name.strip())
    if not needle:
        raise ToolError("diga o nome do elemento")
    candidates = [e for e in backend.elements(window) if role is None or e.role == role]
    exact = [e for e in candidates if fold(e.name) == needle]
    partial = [e for e in candidates if needle in fold(e.name)]
    matches = exact or partial
    if not matches:
        raise ToolError(f"elemento não encontrado: {name}")
    return matches[0]


def search_and_list(
    backend: UiBackend, window: WindowInfo, search_name: str, text: str
) -> list[str]:
    """Põe o texto na caixa de busca da janela e devolve os nomes dos resultados (listas)."""
    box = find_element(backend, window, search_name, role="Edit")
    backend.set_text(box, text)
    names = [e.name for e in backend.elements(window) if e.role == "ListItem" and e.name]
    return names[:MAX_RESULTS]


def search_app(
    backend: UiBackend, window: WindowInfo, search_box: str, contact: str, app_name: str
) -> str:
    """Busca uma pessoa na caixa de busca do app e devolve o nome como o app mostra.

    Nenhum resultado ou mais de um: `ToolError` (o segundo pede o nome completo). Nada de
    número ou e-mail sai daqui: o app só recebe o nome digitado.
    """
    names = search_and_list(backend, window, search_box, contact)
    matches = match_names(names, contact)
    if not matches:
        raise ToolError(f"não achei {contact.strip()} no {app_name}")
    if len(matches) > 1:
        raise ToolError(
            f"há mais de um resultado para {contact.strip()} no {app_name}; diga o nome completo"
        )
    return matches[0]


def build_ui_tools(
    registry: ToolRegistry,
    backend: UiBackend,
    guard: InputGuard | None = None,
) -> ToolRegistry:
    """Registra `click_element` (pede confirmação; respeita a parada de emergência)."""
    state = guard if guard is not None else InputGuard()

    def click_element(window: str, name: str) -> str:
        """Clica num botão ou campo de uma janela, achado pelo nome (título da janela e nome)."""
        target_window = find_window(backend, window)
        element = find_element(backend, target_window, name)
        run_guarded(state, lambda: backend.invoke(element))
        return f"Cliquei em {element.name}."

    registry.add(
        click_element,
        "Clica num botão ou campo de uma janela aberta, achado pelo nome.",
        confirms=True,
    )
    return registry


class PywinautoBackend:
    """Backend real com pywinauto (UI Automation). Importado só quando usado, no Windows."""

    def windows(self) -> list[WindowInfo]:
        from pywinauto import Desktop

        found: list[WindowInfo] = []
        for window in Desktop(backend="uia").windows():
            title = window.window_text()
            if title:
                found.append(WindowInfo(title=title, native=window))
        return found

    def focus(self, window: WindowInfo) -> None:
        window.native.set_focus()

    def elements(self, window: WindowInfo) -> list[UiElement]:
        elements: list[UiElement] = []
        for child in window.native.descendants():
            elements.append(
                UiElement(
                    name=child.window_text() or "",
                    role=child.element_info.control_type or "",
                    native=child,
                )
            )
        return elements

    def invoke(self, element: UiElement) -> None:
        element.native.click_input()

    def set_text(self, element: UiElement, text: str) -> None:
        element.native.set_edit_text(text)

    def read_text(self, element: UiElement) -> str:
        return element.native.window_text() or ""

    def selected(self, window: WindowInfo) -> UiElement | None:
        for child in window.native.descendants(control_type="ListItem"):
            if child.is_selected():
                return UiElement(name=child.window_text() or "", role="ListItem", native=child)
        return None
