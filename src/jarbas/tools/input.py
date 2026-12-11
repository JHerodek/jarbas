"""Ferramentas de teclado e mouse: `type_text`, `press_keys`, `mouse_click` e `mouse_scroll`.

Digitar, apertar atalho e clicar pedem confirmação na tela (pelo registro). Rolar não pede.
A biblioteca (pyautogui) fica atrás de um backend injetado: os testes usam um simulado e
nunca mexem no teclado ou no mouse reais.

Parada de emergência: encostar o mouse no canto da tela interrompe a ação. O controle marca
a parada e cancela as ações seguintes do mesmo pedido, até `begin_request()` ser chamado
pelo início do próximo pedido.
"""

import importlib
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from jarbas.tools.registry import ToolError, ToolRegistry

MAX_TYPE_CHARS = 2000
MAX_SCROLL_CLICKS = 20
MOUSE_BUTTONS = ("left", "right", "middle")

# Atalhos da lista permitida. Comparados como conjunto de teclas, então a ordem não importa.
ALLOWED_COMBOS: frozenset[frozenset[str]] = frozenset(
    frozenset(combo.split("+"))
    for combo in (
        "enter", "esc", "tab", "space", "backspace", "delete",
        "up", "down", "left", "right", "pageup", "pagedown", "home", "end",
        "ctrl+a", "ctrl+c", "ctrl+v", "ctrl+x", "ctrl+z", "ctrl+y",
        "ctrl+s", "ctrl+f", "ctrl+p", "ctrl+n", "ctrl+t", "ctrl+w", "ctrl+enter",
    )
)  # fmt: skip
# Combinações que abrem execução, configuração ou o gerenciador do sistema. Recusadas com
# mensagem própria, antes da lista permitida.
BLOCKED_KEYS: frozenset[str] = frozenset({"win", "winleft", "winright", "super", "meta"})
BLOCKED_COMBOS: frozenset[frozenset[str]] = frozenset(
    frozenset(combo.split("+"))
    for combo in ("ctrl+alt+del", "ctrl+shift+esc", "alt+f4", "win+r", "win+x")
)


class EmergencyStop(Exception):
    """O mouse foi levado ao canto da tela: a ação para agora."""


class InputBackend(Protocol):
    def screen_size(self) -> tuple[int, int]: ...

    def write(self, text: str) -> None: ...

    def press(self, keys: list[str]) -> None: ...

    def click(self, x: int, y: int, button: str, double: bool) -> None: ...

    def scroll(self, clicks: int) -> None: ...


def check_keys(combo: str) -> list[str]:
    """Devolve as teclas do atalho se ele está na lista permitida; senão, `ToolError`."""
    keys = [key.strip().lower() for key in combo.split("+") if key.strip()]
    if not keys:
        raise ToolError("atalho vazio")
    key_set = frozenset(keys)
    if key_set & BLOCKED_KEYS or key_set in BLOCKED_COMBOS:
        raise ToolError("atalho bloqueado: abre o sistema e não é permitido")
    if key_set not in ALLOWED_COMBOS:
        raise ToolError(f"atalho fora da lista permitida: {combo}")
    return keys


@dataclass
class InputControl:
    """Envia as ações ao backend e guarda a parada de emergência entre as ações de um pedido."""

    backend: InputBackend
    stopped: bool = False

    def begin_request(self) -> None:
        """Libera as ações depois de uma parada, no início de um novo pedido do usuário."""
        self.stopped = False

    def run(self, action: Callable[[InputBackend], None]) -> None:
        if self.stopped:
            raise ToolError("parada de emergência acionada; ação cancelada")
        try:
            action(self.backend)
        except EmergencyStop as exc:
            self.stopped = True
            raise ToolError("parada de emergência acionada; ação cancelada") from exc


def build_input_tools(
    registry: ToolRegistry,
    *,
    backend: InputBackend | None = None,
) -> InputControl:
    """Registra as ferramentas de teclado e mouse e devolve o controle da parada de emergência.

    Sem backend, usa o pyautogui na primeira ação. O início de cada pedido do usuário deve
    chamar `control.begin_request()`.
    """
    control = InputControl(backend=backend if backend is not None else PyAutoGuiBackend())

    def type_text(text: str) -> str:
        """Digita um texto na janela em foco (até 2000 caracteres)."""
        if len(text) > MAX_TYPE_CHARS:
            raise ToolError(f"texto acima de {MAX_TYPE_CHARS} caracteres")
        control.run(lambda b: b.write(text))
        return f"digitados {len(text)} caractere(s)"

    def press_keys(combo: str) -> str:
        """Aperta um atalho permitido, como ctrl+s, enter ou esc."""
        keys = check_keys(combo)
        control.run(lambda b: b.press(keys))
        return f"atalho enviado: {combo}"

    def mouse_click(x: int, y: int, button: str = "left", double: bool = False) -> str:
        """Clica num ponto da tela. button: left, right ou middle."""
        if button not in MOUSE_BUTTONS:
            raise ToolError(f"botão desconhecido: {button}")

        def action(b: InputBackend) -> None:
            width, height = b.screen_size()
            if not (0 <= x < width and 0 <= y < height):
                raise ToolError("ponto fora da tela")
            b.click(x, y, button, double)

        control.run(action)
        return "clique enviado"

    def mouse_scroll(amount: int) -> str:
        """Rola a janela em foco; amount positivo sobe, negativo desce (até 20 cliques)."""
        if abs(amount) > MAX_SCROLL_CLICKS or amount == 0:
            raise ToolError(f"rolagem entre 1 e {MAX_SCROLL_CLICKS} cliques, sem zero")
        control.run(lambda b: b.scroll(amount))
        return "rolagem enviada"

    registry.add(
        type_text,
        "Digita um texto na janela em foco.",
        confirms=True,
        params={"text": "Texto exato a digitar"},
    )
    registry.add(
        press_keys,
        "Aperta um atalho permitido, como ctrl+s, enter ou esc.",
        confirms=True,
        params={"combo": "Teclas unidas por +, ex.: ctrl+s, alt+tab, enter"},
    )
    registry.add(
        mouse_click,
        "Clica num ponto da tela.",
        confirms=True,
        params={
            "x": "Posição horizontal em pixels, a partir da esquerda",
            "y": "Posição vertical em pixels, a partir do topo",
            "button": "left, right ou middle. Opcional; padrão left.",
            "double": "true para clique duplo. Opcional.",
        },
    )
    registry.add(
        mouse_scroll,
        "Rola a janela em foco; positivo sobe, negativo desce.",
        params={"amount": "Quantos cliques de rolagem, ex.: 5 sobe, -5 desce"},
    )
    return control


class PyAutoGuiBackend:
    """Carrega o pyautogui só na primeira ação, para o módulo importar em qualquer sistema."""

    def __init__(self) -> None:
        self._module: Any = None

    def _lib(self) -> Any:
        if self._module is None:
            try:
                self._module = importlib.import_module("pyautogui")
            except Exception as exc:  # sem display, sem Windows ou biblioteca ausente
                raise ToolError("teclado e mouse indisponíveis neste sistema") from exc
            self._module.PAUSE = 0.05
            self._module.FAILSAFE = True
        return self._module

    def _guard(self, action: Callable[[Any], None]) -> None:
        lib = self._lib()
        try:
            action(lib)
        except lib.FailSafeException as exc:
            raise EmergencyStop from exc

    def screen_size(self) -> tuple[int, int]:
        size = self._lib().size()
        return int(size[0]), int(size[1])

    def write(self, text: str) -> None:
        self._guard(lambda lib: lib.write(text, interval=0.01))

    def press(self, keys: list[str]) -> None:
        self._guard(lambda lib: lib.hotkey(*keys))

    def click(self, x: int, y: int, button: str, double: bool) -> None:
        self._guard(lambda lib: lib.click(x, y, clicks=2 if double else 1, button=button))

    def scroll(self, clicks: int) -> None:
        self._guard(lambda lib: lib.scroll(clicks))
