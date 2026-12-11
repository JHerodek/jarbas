"""Árvore de acessibilidade simulada para os testes de janela (sem Windows)."""

from jarbas.tools.windows_ui import UiElement, WindowInfo


class FakeUi:
    """Janelas e elementos em memória; registra foco, cliques e textos digitados."""

    def __init__(self, tree: dict[str, list[UiElement]]) -> None:
        self.tree = tree
        self.focused: list[str] = []
        self.invoked: list[str] = []
        self.typed: list[tuple[str, str]] = []

    def windows(self) -> list[WindowInfo]:
        return [WindowInfo(title=title) for title in self.tree]

    def focus(self, window: WindowInfo) -> None:
        self.focused.append(window.title)

    def elements(self, window: WindowInfo) -> list[UiElement]:
        return list(self.tree.get(window.title, []))

    def invoke(self, element: UiElement) -> None:
        self.invoked.append(element.name)

    def set_text(self, element: UiElement, text: str) -> None:
        self.typed.append((element.name, text))
