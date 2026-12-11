"""Árvore de janelas simulada para os testes da acessibilidade. Nada real é tocado."""

from jarbas.tools.windows_ui import UiElement, WindowInfo


class FakeUi:
    def __init__(
        self,
        janelas: dict[str, list[UiElement]] | None = None,
    ) -> None:
        # Título da janela → elementos dela. O identificador da janela é a posição na lista.
        self._titulos = list(janelas or {})
        self._elementos = [janelas[t] for t in self._titulos] if janelas else []
        self.focados: list[int] = []
        self.invocados: list[int] = []
        self.textos_focados: list[int] = []
        self.pausas: list[float] = []

    def windows(self) -> list[WindowInfo]:
        return [WindowInfo(handle=i, title=t) for i, t in enumerate(self._titulos)]

    def focus_window(self, handle: int) -> None:
        self.focados.append(handle)

    def elements(self, window: int) -> list[UiElement]:
        return list(self._elementos[window])

    def focus_element(self, handle: int) -> None:
        self.textos_focados.append(handle)

    def invoke_element(self, handle: int) -> None:
        self.invocados.append(handle)

    def pause(self, seconds: float) -> None:
        self.pausas.append(seconds)


def elemento(handle: int, nome: str, papel: str = "Button", texto: str = "") -> UiElement:
    return UiElement(handle=handle, name=nome, role=papel, text=texto)
