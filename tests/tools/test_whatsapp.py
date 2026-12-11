import asyncio

import pytest
from fakes_ui import FakeUi, elemento

from jarbas.tools.input import InputControl
from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.whatsapp import build_whatsapp_tools
from jarbas.tools.windows_ui import UiElement


class TecladoFalso:
    def __init__(self) -> None:
        self.acoes: list[tuple[str, object]] = []

    def screen_size(self) -> tuple[int, int]:
        return 100, 100

    def write(self, text: str) -> None:
        self.acoes.append(("write", text))

    def press(self, keys: list[str]) -> None:
        self.acoes.append(("press", tuple(keys)))

    def click(self, x: int, y: int, button: str, double: bool) -> None:
        self.acoes.append(("click", (x, y)))

    def scroll(self, clicks: int) -> None:
        self.acoes.append(("scroll", clicks))


def _caixa(texto: str = "") -> UiElement:
    return UiElement(handle=12, name="Digite uma mensagem", role="Edit", text=texto)


def _ui(resultados: list[str], rascunho: str = "", chamada: bool = False) -> FakeUi:
    itens = [elemento(100 + i, nome, "ListItem") for i, nome in enumerate(resultados)]
    botoes = [elemento(20, "Atender"), elemento(21, "Recusar")] if chamada else []
    return FakeUi(
        {
            "WhatsApp": [
                elemento(10, "Pesquisar ou começar uma nova conversa", "Edit"),
                _caixa(rascunho),
                *itens,
                *botoes,
            ],
            "Planilha - Excel": [],
        }
    )


def _registro(ui: FakeUi, escolha: int | None = 0) -> tuple[ToolRegistry, TecladoFalso]:
    teclado = TecladoFalso()
    registro = ToolRegistry()
    build_whatsapp_tools(registro, ui, InputControl(teclado), chooser=lambda _n: escolha)

    async def sim(_nome: str, _args: dict[str, object]) -> bool:
        return True

    registro.set_confirmation(sim, timeout_seconds=1)
    return registro, teclado


def _chamar(registro: ToolRegistry, nome: str, args: dict[str, object]) -> str:
    return asyncio.run(registro.acall(nome, args))


def test_envia_mensagem_depois_de_abrir_a_conversa() -> None:
    ui = _ui(["Ana Souza"])
    registro, teclado = _registro(ui)

    resultado = _chamar(registro, "whatsapp_send", {"contact": "ana", "text": "Oi!"})
    assert resultado == "mensagem enviada para Ana Souza"
    assert ui.invocados == [100]
    assert teclado.acoes == [
        ("press", ("ctrl", "a")),
        ("write", "ana"),
        ("write", "Oi!"),
        ("press", ("enter",)),
    ]


def test_rascunho_na_caixa_faz_parar_sem_enviar() -> None:
    ui = _ui(["Ana Souza"], rascunho="texto que já estava lá")
    registro, teclado = _registro(ui)

    with pytest.raises(ToolError, match="rascunho"):
        _chamar(registro, "whatsapp_send", {"contact": "ana", "text": "Oi!"})
    assert ("press", ("enter",)) not in teclado.acoes
    assert ("write", "Oi!") not in teclado.acoes


def test_varios_contatos_usam_a_escolha_da_tela() -> None:
    ui = _ui(["Ana Souza", "Ana Lima"])
    registro, _ = _registro(ui, escolha=1)

    _chamar(registro, "whatsapp_send", {"contact": "ana", "text": "Oi"})
    assert ui.invocados == [101]


def test_sem_resultado_nao_envia_nada() -> None:
    ui = _ui([])
    registro, teclado = _registro(ui)

    with pytest.raises(ToolError, match="não encontrei contato: Zé"):
        _chamar(registro, "whatsapp_send", {"contact": "Zé", "text": "Oi"})
    assert ("press", ("enter",)) not in teclado.acoes


def test_whatsapp_fechado_diz_que_nao_esta_aberto() -> None:
    registro, _ = _registro(FakeUi({"Planilha - Excel": []}))

    with pytest.raises(ToolError, match="Não encontrei o WhatsApp Desktop aberto"):
        _chamar(registro, "whatsapp_send", {"contact": "ana", "text": "Oi"})


def test_mensagem_vazia_ou_longa_e_recusada() -> None:
    registro, _ = _registro(_ui(["Ana Souza"]))

    with pytest.raises(ToolError, match="mensagem vazia"):
        _chamar(registro, "whatsapp_send", {"contact": "ana", "text": "  "})
    with pytest.raises(ToolError, match="acima de"):
        _chamar(registro, "whatsapp_send", {"contact": "ana", "text": "x" * 1001})


def test_atende_a_chamada() -> None:
    ui = _ui([], chamada=True)
    registro, _ = _registro(ui)

    assert _chamar(registro, "whatsapp_answer", {"accept": True}) == "chamada atendida"
    assert ui.invocados == [20]


def test_recusa_a_chamada() -> None:
    ui = _ui([], chamada=True)
    registro, _ = _registro(ui)

    assert _chamar(registro, "whatsapp_answer", {"accept": False}) == "chamada recusada"
    assert ui.invocados == [21]


def test_sem_chamada_recusa_e_nao_clica() -> None:
    ui = _ui([], chamada=False)
    registro, _ = _registro(ui)

    with pytest.raises(ToolError, match="não há chamada"):
        _chamar(registro, "whatsapp_answer", {"accept": True})
    assert ui.invocados == []
