"""Árvore de acessibilidade simulada para os testes de janela (sem Windows)."""

from jarbas.tools.windows_ui import UiElement, WindowInfo


class FakeUi:
    """Janelas e elementos em memória; registra foco, cliques e textos digitados."""

    def __init__(
        self, tree: dict[str, list[UiElement]], texts: dict[str, str] | None = None
    ) -> None:
        self.tree = tree
        # Texto atual de cada campo, por nome (ex.: rascunho na caixa de mensagem).
        self.texts: dict[str, str] = dict(texts or {})
        self.focused: list[str] = []
        self.invoked: list[str] = []
        self.typed: list[tuple[str, str]] = []
        self.selected_name: str | None = None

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

    def read_text(self, element: UiElement) -> str:
        return self.texts.get(element.name, "")

    def selected(self, window: WindowInfo) -> UiElement | None:
        for element in self.tree.get(window.title, []):
            if element.name == self.selected_name:
                return element
        return None


class FakeKeys:
    """Teclado simulado: registra texto digitado e atalhos, sem mexer no teclado real."""

    def __init__(self) -> None:
        self.actions: list[tuple[str, object]] = []

    def write(self, text: str) -> None:
        self.actions.append(("write", text))

    def hotkey(self, keys: tuple[str, ...]) -> None:
        self.actions.append(("hotkey", keys))

    def click(self, x: int, y: int, button: str, double: bool) -> None:
        self.actions.append(("click", (x, y)))

    def scroll(self, clicks: int) -> None:
        self.actions.append(("scroll", clicks))

    def screen_size(self) -> tuple[int, int]:
        return (1920, 1080)
