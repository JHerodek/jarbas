import pytest
from fakes_ui import FakeUi

from jarbas.tools.input import InputControl
from jarbas.tools.office_online import NOT_FOUND_MESSAGE, build_office_online_tools
from jarbas.tools.registry import ToolError, ToolRegistry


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


def _registro(ui: FakeUi) -> tuple[ToolRegistry, TecladoFalso]:
    teclado = TecladoFalso()
    registro = build_office_online_tools(ToolRegistry(), InputControl(teclado), ui)
    return registro, teclado


def test_acha_word_online_no_navegador_e_busca_o_termo() -> None:
    ui = FakeUi({"Relatório Anual - Word online - Microsoft Edge": [], "Outlook - Chrome": []})
    registro, teclado = _registro(ui)

    resultado = registro.call("office_online_find", {"term": "orçamento"})
    assert ui.focados == [0]
    assert teclado.acoes == [("press", ("ctrl", "f")), ("write", "orçamento")]
    assert resultado == "busca enviada no documento aberto"


def test_sem_documento_office_no_navegador_devolve_a_mensagem_definida() -> None:
    ui = FakeUi({"Planilha - Excel - Explorador de Arquivos": [], "Chat - Teams": []})
    registro, teclado = _registro(ui)

    with pytest.raises(ToolError) as erro:
        registro.call("office_online_find", {"term": "x"})
    assert str(erro.value) == NOT_FOUND_MESSAGE
    assert teclado.acoes == []


def test_termo_vazio_ou_grande_demais_e_recusado() -> None:
    registro, teclado = _registro(FakeUi({"Apresentação - PowerPoint - Firefox": []}))

    with pytest.raises(ToolError, match="termo vazio"):
        registro.call("office_online_find", {"term": "   "})
    with pytest.raises(ToolError, match="acima de"):
        registro.call("office_online_find", {"term": "x" * 2001})
    assert teclado.acoes == []


def test_nao_pede_confirmacao() -> None:
    registro, _ = _registro(FakeUi({"Planilha - Excel - Chrome": []}))
    # Chamada direta: roda sem confirmação, como decidido na F8-T01.
    registro.call("office_online_find", {"term": "soma"})
