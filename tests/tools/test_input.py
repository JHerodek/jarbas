"""AC004 a AC006: atalhos permitidos, teclado e mouse com backend simulado, parada de emergência."""

import asyncio
from typing import Any

import pytest

from jarbas.tools.input import MAX_TEXT_LENGTH, EmergencyStop, InputGuard, build_input_tools
from jarbas.tools.registry import ToolError, ToolRegistry


class FakeInput:
    """Backend simulado: registra cada ação; pode 'sinalizar o canto' numa ação dada."""

    def __init__(self, corner_on: str | None = None) -> None:
        self.actions: list[tuple[str, Any]] = []
        self.corner_on = corner_on

    def _record(self, name: str, *args: Any) -> None:
        if self.corner_on == name:
            raise EmergencyStop
        self.actions.append((name, args))

    def write(self, text: str) -> None:
        self._record("write", text)

    def hotkey(self, keys: tuple[str, ...]) -> None:
        self._record("hotkey", keys)

    def click(self, x: int, y: int, button: str, double: bool) -> None:
        self._record("click", x, y, button, double)

    def scroll(self, clicks: int) -> None:
        self._record("scroll", clicks)

    def screen_size(self) -> tuple[int, int]:
        return (1920, 1080)


async def _sim(name: str, args: dict[str, Any]) -> bool:
    """Confirmação da tela que sempre diz sim (o usuário aprovou a ação)."""
    return True


def _registry(backend: FakeInput, guard: InputGuard | None = None) -> ToolRegistry:
    registry = build_input_tools(ToolRegistry(), backend=backend, guard=guard)
    registry.set_confirmation(_sim, timeout_seconds=5)
    return registry


def _call(registry: ToolRegistry, name: str, args: dict[str, Any]) -> Any:
    """Executa pelo caminho dos motores: `acall`, que passa pela confirmação."""
    return asyncio.run(registry.acall(name, args))


@pytest.mark.parametrize(
    ("combo", "esperado"),
    [
        ("ctrl+s", ("ctrl", "s")),
        ("Ctrl+S", ("ctrl", "s")),
        ("enter", ("enter",)),
        ("s+ctrl", ("s", "ctrl")),
    ],
)
def test_atalhos_permitidos_chegam_ao_backend(combo: str, esperado: tuple[str, ...]) -> None:
    backend = FakeInput()
    registry = _registry(backend)

    _call(registry, "press_keys", {"combo": combo})

    assert backend.actions == [("hotkey", (esperado,))]


@pytest.mark.parametrize(
    "combo",
    [
        "win+r",
        "win+x",
        "win",
        "lwin+d",
        "ctrl+alt+del",
        "ctrl+shift+esc",
        "alt+f4",
        "ctrl+esc",
        "ctrl+shift+s",  # fora da lista permitida
        "f12",
        "",
    ],
)
def test_atalhos_bloqueados_ou_fora_da_lista_sao_recusados(combo: str) -> None:
    backend = FakeInput()
    registry = _registry(backend)

    with pytest.raises(ToolError):
        _call(registry, "press_keys", {"combo": combo})
    assert backend.actions == []


def test_digitar_manda_o_texto_ao_backend() -> None:
    backend = FakeInput()
    registry = _registry(backend)

    _call(registry, "type_text", {"text": "Olá, mundo"})

    assert backend.actions == [("write", ("Olá, mundo",))]


def test_digitar_recusa_texto_acima_do_limite() -> None:
    backend = FakeInput()
    registry = _registry(backend)

    with pytest.raises(ToolError, match="longo demais"):
        _call(registry, "type_text", {"text": "a" * (MAX_TEXT_LENGTH + 1)})
    assert backend.actions == []


def test_clique_dentro_da_tela_chega_ao_backend() -> None:
    backend = FakeInput()
    registry = _registry(backend)

    _call(registry, "mouse_click", {"x": 500, "y": 300, "button": "right", "double": True})

    assert backend.actions == [("click", (500, 300, "right", True))]


@pytest.mark.parametrize(("x", "y"), [(-1, 10), (10, -1), (1920, 10), (10, 1080), (0, 0)])
def test_clique_fora_da_tela_ou_no_canto_e_recusado(x: int, y: int) -> None:
    backend = FakeInput()
    registry = _registry(backend)

    with pytest.raises(ToolError):
        _call(registry, "mouse_click", {"x": x, "y": y})
    assert backend.actions == []


def test_clique_com_botao_desconhecido_e_recusado() -> None:
    registry = _registry(FakeInput())

    with pytest.raises(ToolError, match="botão desconhecido"):
        _call(registry, "mouse_click", {"x": 5, "y": 5, "button": "wheel"})


def test_rolagem_chega_ao_backend_e_tem_limite() -> None:
    backend = FakeInput()
    registry = _registry(backend)

    _call(registry, "mouse_scroll", {"amount": -3})
    with pytest.raises(ToolError, match="limite"):
        _call(registry, "mouse_scroll", {"amount": 51})
    assert backend.actions == [("scroll", (-3,))]


def test_parada_de_emergencia_interrompe_e_cancela_as_seguintes() -> None:
    backend = FakeInput(corner_on="write")
    guard = InputGuard()
    registry = _registry(backend, guard)

    with pytest.raises(ToolError, match="interrompidas"):
        _call(registry, "type_text", {"text": "primeira"})
    assert guard.stopped is True

    with pytest.raises(ToolError, match="interrompidas"):
        _call(registry, "press_keys", {"combo": "enter"})
    with pytest.raises(ToolError, match="interrompidas"):
        _call(registry, "mouse_scroll", {"amount": 1})
    assert backend.actions == []


def test_novo_pedido_libera_as_acoes_depois_da_parada() -> None:
    backend = FakeInput(corner_on="write")
    guard = InputGuard()
    registry = _registry(backend, guard)
    with pytest.raises(ToolError):
        _call(registry, "type_text", {"text": "x"})

    backend.corner_on = None
    guard.reset()
    _call(registry, "press_keys", {"combo": "esc"})

    assert backend.actions == [("hotkey", (("esc",),))]


def test_acoes_que_digitam_clicam_ou_apertam_pedem_confirmacao() -> None:
    perguntadas: list[str] = []

    async def confirma(name: str, args: dict[str, Any]) -> bool:
        perguntadas.append(name)
        return True

    backend = FakeInput()
    registry = _registry(backend)
    registry.set_confirmation(confirma, timeout_seconds=5)

    asyncio.run(registry.acall("type_text", {"text": "oi"}))
    asyncio.run(registry.acall("press_keys", {"combo": "enter"}))
    asyncio.run(registry.acall("mouse_click", {"x": 3, "y": 4}))
    asyncio.run(registry.acall("mouse_scroll", {"amount": 2}))

    assert perguntadas == ["type_text", "press_keys", "mouse_click"]
    assert len(backend.actions) == 4


def test_digitar_sem_confirmacao_aprovada_nao_chega_ao_backend() -> None:
    async def recusa(name: str, args: dict[str, Any]) -> bool:
        return False

    backend = FakeInput()
    registry = _registry(backend)
    registry.set_confirmation(recusa, timeout_seconds=5)

    with pytest.raises(ToolError, match="recusada"):
        asyncio.run(registry.acall("type_text", {"text": "oi"}))
    assert backend.actions == []
