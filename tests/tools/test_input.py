import asyncio

import pytest

from jarbas.tools.input import (
    MAX_SCROLL_CLICKS,
    MAX_TYPE_CHARS,
    EmergencyStop,
    build_input_tools,
)
from jarbas.tools.registry import Confirm, ToolError, ToolRegistry

LARGURA, ALTURA = 1920, 1080


class BackendFalso:
    """Registra as ações. Pode simular a parada de emergência numa ação escolhida."""

    def __init__(self, parar_em: str | None = None) -> None:
        self.parar_em = parar_em
        self.acoes: list[tuple[str, tuple[object, ...]]] = []

    def _gravar(self, nome: str, *args: object) -> None:
        if self.parar_em == nome:
            raise EmergencyStop
        self.acoes.append((nome, args))

    def screen_size(self) -> tuple[int, int]:
        return LARGURA, ALTURA

    def write(self, text: str) -> None:
        self._gravar("write", text)

    def press(self, keys: list[str]) -> None:
        self._gravar("press", tuple(keys))

    def click(self, x: int, y: int, button: str, double: bool) -> None:
        self._gravar("click", x, y, button, double)

    def scroll(self, clicks: int) -> None:
        self._gravar("scroll", clicks)


def _registro(backend: BackendFalso | None = None) -> tuple[ToolRegistry, BackendFalso]:
    backend = backend or BackendFalso()
    registro = ToolRegistry()
    control = build_input_tools(registro, backend=backend)
    assert control.backend is backend
    registro.set_confirmation(_sempre(True), timeout_seconds=1)
    return registro, backend


def _sempre(valor: bool) -> Confirm:
    async def confirma(_nome: str, _args: dict[str, object]) -> bool:
        return valor

    return confirma


def _chamar(registro: ToolRegistry, nome: str, args: dict[str, object]) -> object:
    return asyncio.run(registro.acall(nome, args))


@pytest.mark.parametrize(
    "combo", ["win+r", "win+x", "win", "ctrl+alt+del", "ctrl+shift+esc", "alt+f4", "Win+E"]
)
def test_recusa_atalhos_bloqueados(combo: str) -> None:
    registro, backend = _registro()

    with pytest.raises(ToolError):
        _chamar(registro, "press_keys", {"combo": combo})
    assert backend.acoes == []


def test_qualquer_combinacao_com_win_e_recusada() -> None:
    registro, backend = _registro()

    for combo in ("win+d", "ctrl+win+s", "win+shift+s"):
        with pytest.raises(ToolError, match="bloqueado"):
            _chamar(registro, "press_keys", {"combo": combo})
    assert backend.acoes == []


def test_atalho_permitido_e_enviado() -> None:
    registro, backend = _registro()

    _chamar(registro, "press_keys", {"combo": "ctrl+s"})
    _chamar(registro, "press_keys", {"combo": "esc"})
    assert backend.acoes == [("press", (("ctrl", "s"),)), ("press", (("esc",),))]


def test_atalho_fora_da_lista_e_recusado() -> None:
    registro, backend = _registro()

    with pytest.raises(ToolError, match="fora da lista"):
        _chamar(registro, "press_keys", {"combo": "ctrl+alt+t"})
    assert backend.acoes == []


def test_digitar_envia_texto_e_recusa_acima_do_limite() -> None:
    registro, backend = _registro()

    _chamar(registro, "type_text", {"text": "olá"})
    assert backend.acoes == [("write", ("olá",))]

    with pytest.raises(ToolError, match=str(MAX_TYPE_CHARS)):
        _chamar(registro, "type_text", {"text": "x" * (MAX_TYPE_CHARS + 1)})
    assert len(backend.acoes) == 1


def test_clique_envia_coordenadas_validas() -> None:
    registro, backend = _registro()

    _chamar(registro, "mouse_click", {"x": 10, "y": 20, "button": "right", "double": True})
    assert backend.acoes == [("click", (10, 20, "right", True))]


@pytest.mark.parametrize(("x", "y"), [(-1, 10), (10, -1), (LARGURA, 10), (10, ALTURA)])
def test_clique_fora_da_tela_e_recusado(x: int, y: int) -> None:
    registro, backend = _registro()

    with pytest.raises(ToolError, match="fora da tela"):
        _chamar(registro, "mouse_click", {"x": x, "y": y})
    assert backend.acoes == []


def test_botao_desconhecido_e_recusado() -> None:
    registro, backend = _registro()

    with pytest.raises(ToolError, match="botão desconhecido"):
        _chamar(registro, "mouse_click", {"x": 1, "y": 1, "button": "x9"})
    assert backend.acoes == []


def test_rolagem_com_limite_e_sem_confirmacao() -> None:
    registro, backend = _registro()

    registro.call("mouse_scroll", {"amount": -3})  # sem confirmação, roda direto
    assert backend.acoes == [("scroll", (-3,))]
    with pytest.raises(ToolError):
        registro.call("mouse_scroll", {"amount": MAX_SCROLL_CLICKS + 1})
    with pytest.raises(ToolError):
        registro.call("mouse_scroll", {"amount": 0})


def test_acoes_que_digitam_ou_clicam_pedem_confirmacao() -> None:
    registro, backend = _registro()
    registro.set_confirmation(_sempre(False), timeout_seconds=1)

    for nome, args in (
        ("type_text", {"text": "a"}),
        ("press_keys", {"combo": "enter"}),
        ("mouse_click", {"x": 1, "y": 1}),
    ):
        with pytest.raises(ToolError, match="recusada"):
            _chamar(registro, nome, args)
    assert backend.acoes == []


def test_parada_de_emergencia_cancela_as_acoes_restantes_do_pedido() -> None:
    backend = BackendFalso(parar_em="click")
    registro, _ = _registro(backend)

    _chamar(registro, "type_text", {"text": "antes"})
    with pytest.raises(ToolError, match="parada de emergência"):
        _chamar(registro, "mouse_click", {"x": 5, "y": 5})
    with pytest.raises(ToolError, match="parada de emergência"):
        _chamar(registro, "press_keys", {"combo": "enter"})
    with pytest.raises(ToolError, match="parada de emergência"):
        registro.call("mouse_scroll", {"amount": 2})
    assert backend.acoes == [("write", ("antes",))]


def test_novo_pedido_libera_as_acoes_depois_da_parada() -> None:
    backend = BackendFalso(parar_em="click")
    registro = ToolRegistry()
    control = build_input_tools(registro, backend=backend)
    registro.set_confirmation(_sempre(True), timeout_seconds=1)

    with pytest.raises(ToolError):
        _chamar(registro, "mouse_click", {"x": 1, "y": 1})
    control.begin_request()
    backend.parar_em = None
    _chamar(registro, "press_keys", {"combo": "enter"})
    assert backend.acoes == [("press", (("enter",),))]
