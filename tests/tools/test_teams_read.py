import pytest
from fakes_ui import FakeUi, elemento
from test_summaries import AGORA, CaixaFalsa, Marcas, TecladoFalso

from jarbas.tools.input import InputControl
from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.summaries import (
    ENGINE_REFUSAL,
    TEAMS_NOT_OPEN,
    SummaryRound,
    build_summary_tools,
)
from jarbas.tools.windows_ui import UiElement


class TeamsFalso(FakeUi):
    """Árvore que muda quando um chat é aberto: a lista fica, as mensagens são as do chat."""

    def __init__(self, chats: dict[str, list[str]], lidos: set[str]) -> None:
        self._chats = chats
        self._lidos = lidos
        self._aberto: str | None = None
        self.abertos_em_ordem: list[str] = []
        super().__init__({"Chat | Teams": []})

    def elements(self, window: int) -> list[UiElement]:
        lista = [
            elemento(
                100 + i,
                f"{nome}, mensagens não lidas" if nome in self._lidos else nome,
                "ListItem",
            )
            for i, nome in enumerate(self._chats)
        ]
        mensagens = [
            UiElement(handle=900 + j, name=texto, role="Text")
            for j, texto in enumerate(self._chats.get(self._aberto or "", []))
        ]
        return [*lista, *mensagens]

    def invoke_element(self, handle: int) -> None:
        nome = list(self._chats)[handle - 100]
        self.abertos_em_ordem.append(nome)
        self._aberto = nome
        self.invocados.append(handle)


def _registro(ui: FakeUi, motor: str = "claude", parada: bool = False):  # type: ignore[no-untyped-def]
    control = InputControl(TecladoFalso())
    control.stopped = parada
    registro = ToolRegistry()
    build_summary_tools(
        registro,
        outlook=CaixaFalsa([]),
        ui=ui,
        control=control,
        rounds=SummaryRound(marks=Marcas(), clock=lambda: AGORA),
        engine=lambda: motor,
    )
    return registro


def test_abre_so_os_chats_nao_lidos_e_le_as_mensagens() -> None:
    ui = TeamsFalso(
        {"Ana Souza": ["Oi, tudo bem?"], "Projeto X": ["Reunião às 14h"], "Carla": ["Ok"]},
        lidos={"Ana Souza", "Carla"},
    )
    registro = _registro(ui)

    texto = registro.call("summarize_teams", {})
    assert ui.abertos_em_ordem == ["Ana Souza", "Carla"]
    assert "Oi, tudo bem?" in texto
    assert "Ok" in texto
    assert "Reunião" not in texto


def test_sem_chat_nao_lido_diz_isso_e_nao_abre_nada() -> None:
    ui = TeamsFalso({"Ana": ["oi"]}, lidos=set())
    registro = _registro(ui)

    assert registro.call("summarize_teams", {}) == "Nenhum chat não lido no Teams."
    assert ui.abertos_em_ordem == []


def test_teams_fechado_pede_para_abrir() -> None:
    registro = _registro(FakeUi({"Planilha - Excel": []}))
    with pytest.raises(ToolError) as erro:
        registro.call("summarize_teams", {})
    assert str(erro.value) == TEAMS_NOT_OPEN


def test_parada_de_emergencia_interrompe_a_leitura() -> None:
    ui = TeamsFalso({"Ana": ["oi"]}, lidos={"Ana"})
    registro = _registro(ui, parada=True)

    with pytest.raises(ToolError, match="interrompida"):
        registro.call("summarize_teams", {})
    assert ui.abertos_em_ordem == []


def test_estrutura_inesperada_nao_inventa_conteudo() -> None:
    # Chat não lido sem nenhuma mensagem visível: não há o que resumir, e nada é inventado.
    ui = TeamsFalso({"Ana": []}, lidos={"Ana"})
    registro = _registro(ui)

    texto = registro.call("summarize_teams", {})
    assert texto == "Nenhum chat não lido no Teams."


def test_motor_nao_identificado_recusa_o_teams_sem_abrir_chat() -> None:
    ui = TeamsFalso({"Ana": ["oi"]}, lidos={"Ana"})
    registro = _registro(ui, motor="")

    with pytest.raises(ToolError) as erro:
        registro.call("summarize_teams", {})
    assert str(erro.value) == ENGINE_REFUSAL
    assert ui.abertos_em_ordem == []
