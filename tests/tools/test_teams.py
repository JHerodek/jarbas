import asyncio

import pytest
from fakes_ui import FakeUi, elemento

from jarbas.tools.input import InputControl
from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.teams import build_teams_tools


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


def _ui(resultados: list[str] | None = None) -> FakeUi:
    itens = [elemento(100 + i, nome, "ListItem") for i, nome in enumerate(resultados or [])]
    return FakeUi(
        {
            "Chat | Ana Souza | Microsoft Teams": [
                elemento(10, "Pesquisar", "Edit"),
                elemento(11, "Chamada de áudio"),
                elemento(12, "Chamada de vídeo"),
                *itens,
            ],
            "Planilha - Excel": [],
        }
    )


def _registro(ui: FakeUi, escolha: int | None = 0) -> tuple[ToolRegistry, TecladoFalso]:
    teclado = TecladoFalso()
    registro = ToolRegistry()
    build_teams_tools(registro, ui, InputControl(teclado), chooser=lambda _n: escolha)

    async def sim(_nome: str, _args: dict[str, object]) -> bool:
        return True

    registro.set_confirmation(sim, timeout_seconds=1)
    return registro, teclado


def _chamar(registro: ToolRegistry, nome: str, args: dict[str, object]) -> str:
    return asyncio.run(registro.acall(nome, args))


def test_liga_em_audio_pela_busca_e_pelo_chat() -> None:
    ui = _ui(["Ana Souza"])
    registro, teclado = _registro(ui)

    resultado = _chamar(registro, "teams_call", {"contact": "ana"})
    assert resultado == "chamada de áudio iniciada com Ana Souza"
    assert teclado.acoes == [("press", ("ctrl", "a")), ("write", "ana")]
    assert ui.textos_focados == [10]
    assert ui.invocados == [100, 11]  # resultado da busca, depois o botão de áudio
    assert ui.pausas == [1.0, 1.0]


def test_video_usa_o_botao_de_video() -> None:
    ui = _ui(["Ana Souza"])
    registro, _ = _registro(ui)

    _chamar(registro, "teams_call", {"contact": "Ana Souza", "video": True})
    assert ui.invocados == [100, 12]


def test_varios_resultados_pedem_escolha_na_tela() -> None:
    ui = _ui(["Ana Souza", "Ana Lima"])
    escolhidos: list[list[str]] = []
    registro = ToolRegistry()

    def escolhe(nomes: list[str]) -> int | None:
        escolhidos.append(nomes)
        return 1

    build_teams_tools(registro, ui, InputControl(TecladoFalso()), chooser=escolhe)

    async def sim(_n: str, _a: dict[str, object]) -> bool:
        return True

    registro.set_confirmation(sim, timeout_seconds=1)
    _chamar(registro, "teams_call", {"contact": "ana"})
    assert escolhidos == [["Ana Souza", "Ana Lima"]]
    assert ui.invocados == [101, 11]


def test_sem_resultado_diz_que_nao_achou_e_nao_chama() -> None:
    ui = _ui([])
    registro, _ = _registro(ui)

    with pytest.raises(ToolError, match="não encontrei contato: Zé"):
        _chamar(registro, "teams_call", {"contact": "Zé"})
    assert ui.invocados == []


def test_teams_fechado_diz_que_nao_esta_aberto() -> None:
    registro, _ = _registro(FakeUi({"Planilha - Excel": []}))

    with pytest.raises(ToolError, match="Não encontrei o Teams aberto"):
        _chamar(registro, "teams_call", {"contact": "ana"})


def test_botao_de_chamada_ausente_nao_clica_em_outro_lugar() -> None:
    ui = FakeUi(
        {
            "Chat | Ana | Microsoft Teams": [
                elemento(10, "Pesquisar", "Edit"),
                elemento(100, "Ana Souza", "ListItem"),
            ]
        }
    )
    registro, _ = _registro(ui)

    with pytest.raises(ToolError, match="botão de chamada de áudio"):
        _chamar(registro, "teams_call", {"contact": "ana"})
    assert ui.invocados == [100]


def test_encerrar_manda_o_atalho_para_a_janela_do_teams() -> None:
    ui = _ui()
    registro, teclado = _registro(ui)

    _chamar(registro, "teams_hang_up", {})
    assert ui.focados == [0]
    assert teclado.acoes == [("press", ("ctrl", "shift", "h"))]


def test_teams_hang_up_pede_confirmacao() -> None:
    registro = ToolRegistry()
    build_teams_tools(registro, _ui(), InputControl(TecladoFalso()))
    with pytest.raises(ToolError, match="confirmação"):
        registro.call("teams_hang_up", {})
