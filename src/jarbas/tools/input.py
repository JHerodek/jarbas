"""Teclado e mouse por ações fechadas, com parada de emergência (F8-T04).

Nenhum texto do motor vira comando livre: só existem digitar, apertar um atalho da lista
permitida, clicar num ponto da tela e rolar (o clique em elemento de janela vem em F8-T05).

Parada de emergência: levar o mouse ao canto superior esquerdo interrompe a ação em curso
(o backend levanta `EmergencyStop`). Depois disso, as ações seguintes são recusadas até o
próximo pedido do usuário (`InputGuard.reset`).

Ações que digitam, apertam teclas ou clicam pedem confirmação no registro (`confirms=True`).
A biblioteca de teclado e mouse (pyautogui) é importada só quando uma ação roda.
"""

from collections.abc import Callable
from typing import Any, Protocol

from jarbas.tools.registry import ToolError, ToolRegistry

MAX_TEXT_LENGTH = 2000
MAX_SCROLL_CLICKS = 50
BUTTONS: frozenset[str] = frozenset({"left", "right", "middle"})
WINDOWS_KEYS: frozenset[str] = frozenset({"win", "lwin", "rwin"})
# Combinações bloqueadas com mensagem própria: sistema, execução e troca de tarefa.
BLOCKED_COMBOS: frozenset[frozenset[str]] = frozenset(
    {
        frozenset({"alt", "f4"}),
        frozenset({"ctrl", "alt", "del"}),
        frozenset({"ctrl", "shift", "esc"}),
        frozenset({"ctrl", "esc"}),
    }
)
# Atalhos permitidos, como conjuntos de teclas: a ordem não importa (ctrl+s == s+ctrl).
ALLOWED_COMBOS: frozenset[frozenset[str]] = frozenset(
    frozenset(keys.split("+"))
    for keys in (
        "enter",
        "esc",
        "tab",
        "space",
        "backspace",
        "delete",
        "up",
        "down",
        "left",
        "right",
        "pageup",
        "pagedown",
        "home",
        "end",
        "f5",
        "shift+tab",
        "ctrl+s",
        "ctrl+c",
        "ctrl+v",
        "ctrl+x",
        "ctrl+z",
        "ctrl+y",
        "ctrl+a",
        "ctrl+f",
        "ctrl+p",
        "ctrl+n",
        "ctrl+o",
        "ctrl+w",
        "ctrl+t",
        "ctrl+home",
        "ctrl+end",
        "ctrl+enter",
    )
)
STOPPED_MESSAGE = "ações de teclado e mouse interrompidas"


class EmergencyStop(Exception):
    """Mouse levado ao canto: a ação em curso foi interrompida pelo usuário."""


class InputBackend(Protocol):
    """O que o Jarbas precisa do teclado e do mouse. Os testes usam uma versão simulada."""

    def write(self, text: str) -> None:
        """Digita o texto na janela em foco."""
        ...

    def hotkey(self, keys: tuple[str, ...]) -> None:
        """Aperta as teclas juntas, na ordem dada."""
        ...

    def click(self, x: int, y: int, button: str, double: bool) -> None:
        """Move até o ponto e clica."""
        ...

    def scroll(self, clicks: int) -> None:
        """Rola a janela em foco (positivo sobe, negativo desce)."""
        ...

    def screen_size(self) -> tuple[int, int]:
        """Largura e altura da tela principal, em pixels."""
        ...


class InputGuard:
    """Estado da parada de emergência: depois de acionada, recusa ações até `reset`."""

    def __init__(self) -> None:
        self.stopped = False

    def reset(self) -> None:
        """Chamado a cada pedido novo do usuário."""
        self.stopped = False


class PyAutoGuiBackend:
    """Backend real com pyautogui; o canto superior esquerdo é a parada de emergência."""

    def __init__(self) -> None:
        # pyautogui não publica tipos; o módulo é guardado como Any, de propósito.
        self._gui: Any = None

    def _module(self) -> Any:
        if self._gui is None:
            import pyautogui

            pyautogui.FAILSAFE = True
            self._gui = pyautogui
        return self._gui

    def _guarded(self, action: Callable[[Any], object]) -> None:
        gui = self._module()
        try:
            action(gui)
        except gui.FailSafeException as exc:
            raise EmergencyStop from exc

    def write(self, text: str) -> None:
        self._guarded(lambda gui: gui.write(text, interval=0.01))

    def hotkey(self, keys: tuple[str, ...]) -> None:
        self._guarded(lambda gui: gui.hotkey(*keys))

    def click(self, x: int, y: int, button: str, double: bool) -> None:
        self._guarded(lambda gui: gui.click(x=x, y=y, button=button, clicks=2 if double else 1))

    def scroll(self, clicks: int) -> None:
        self._guarded(lambda gui: gui.scroll(clicks))

    def screen_size(self) -> tuple[int, int]:
        width, height = self._module().size()
        return int(width), int(height)


def run_guarded(state: InputGuard, action: Callable[[], object]) -> None:
    """Roda uma ação de teclado ou mouse respeitando a parada de emergência.

    Se a parada já foi acionada, recusa; se o mouse for ao canto durante a ação, marca a parada
    e recusa. Quem chama não precisa conhecer `EmergencyStop`.
    """
    if state.stopped:
        raise ToolError(STOPPED_MESSAGE)
    try:
        action()
    except EmergencyStop as exc:
        state.stopped = True
        raise ToolError(STOPPED_MESSAGE) from exc


def check_combo(combo: str) -> tuple[str, ...]:
    """Valida um atalho e devolve as teclas; levanta `ToolError` se não for permitido."""
    tokens = tuple(part.strip().lower() for part in combo.split("+") if part.strip())
    if not tokens:
        raise ToolError("diga o atalho de teclas")
    if WINDOWS_KEYS & set(tokens):
        raise ToolError(f"atalho bloqueado pelo Jarbas: {combo} (tecla do Windows)")
    if frozenset(tokens) in BLOCKED_COMBOS:
        raise ToolError(f"atalho bloqueado pelo Jarbas: {combo}")
    if frozenset(tokens) not in ALLOWED_COMBOS:
        raise ToolError(f"atalho fora da lista permitida: {combo}")
    return tokens


def build_input_tools(
    registry: ToolRegistry,
    backend: InputBackend | None = None,
    guard: InputGuard | None = None,
) -> ToolRegistry:
    """Registra `type_text`, `press_keys`, `mouse_click` e `mouse_scroll`."""
    device: InputBackend = backend if backend is not None else PyAutoGuiBackend()
    state = guard if guard is not None else InputGuard()

    def act(action: Callable[[], object]) -> None:
        run_guarded(state, action)

    def type_text(text: str) -> str:
        """Digita o texto na janela em foco (até 2000 caracteres)."""
        if not text:
            raise ToolError("nada para digitar")
        if len(text) > MAX_TEXT_LENGTH:
            raise ToolError(f"texto longo demais: o limite é {MAX_TEXT_LENGTH} caracteres")
        act(lambda: device.write(text))
        return "Texto digitado."

    def press_keys(combo: str) -> str:
        """Aperta um atalho da lista permitida, por exemplo ctrl+s, enter ou esc."""
        keys = check_combo(combo)
        act(lambda: device.hotkey(keys))
        return f"Atalho {combo} apertado."

    def mouse_click(x: int, y: int, button: str = "left", double: bool = False) -> str:
        """Clica num ponto da tela. Recusa pontos fora da tela e o canto de parada."""
        if button not in BUTTONS:
            raise ToolError(f"botão desconhecido: {button}; use left, right ou middle")
        width, height = device.screen_size()
        if not (0 <= x < width and 0 <= y < height):
            raise ToolError("ponto fora da tela")
        if x == 0 and y == 0:
            raise ToolError("ponto no canto de parada de emergência")
        act(lambda: device.click(x, y, button, double))
        return "Clique feito."

    def mouse_scroll(amount: int) -> str:
        """Rola a janela em foco: positivo sobe, negativo desce (até 50 cliques)."""
        if amount == 0 or abs(amount) > MAX_SCROLL_CLICKS:
            raise ToolError(f"rolagem fora do limite de {MAX_SCROLL_CLICKS} cliques")
        act(lambda: device.scroll(amount))
        return "Rolagem feita."

    registry.add(
        type_text, "Digita um texto na janela em foco (até 2000 caracteres).", confirms=True
    )
    registry.add(
        press_keys,
        "Aperta um atalho permitido, por exemplo ctrl+s, enter, esc ou tab.",
        confirms=True,
    )
    registry.add(
        mouse_click,
        "Clica num ponto da tela (x e y em pixels); botão left, right ou middle.",
        confirms=True,
    )
    registry.add(mouse_scroll, "Rola a janela em foco; positivo sobe, negativo desce.")
    return registry
