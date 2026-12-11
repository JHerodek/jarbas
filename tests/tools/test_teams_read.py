"""AC018: leitura do Teams só dos chats não lidos, volta ao chat anterior, para na parada de
emergência, avisa com Teams fechado e não inventa conteúdo sem a estrutura esperada."""

from fakes_ui import FakeUi

from jarbas.tools.input import EmergencyStop, InputGuard
from jarbas.tools.registry import ToolError
from jarbas.tools.teams import UNREADABLE, ChatMessages, read_unread_chats
from jarbas.tools.windows_ui import UiElement, WindowInfo

TEAMS = "Chat | Microsoft Teams"
BIA = "Bia Ribeiro, não lida"
ANA = "Ana Souza, não lida"
CARLOS = "Carlos Lima"


class FakeTeams(FakeUi):
    """Teams simulado: abrir um chat mostra as mensagens dele; a seleção muda ao abrir."""

    def __init__(
        self,
        rows: list[str],
        messages: dict[str, list[str]],
        selected: str,
        stop_on: str | None = None,
    ) -> None:
        super().__init__({TEAMS: [UiElement(name, "ListItem") for name in rows]})
        self.messages = messages
        self.opened: str | None = None
        self.selected_name = selected
        self.stop_on = stop_on

    def elements(self, window: WindowInfo) -> list[UiElement]:
        items = list(self.tree.get(window.title, []))
        if self.opened is not None:
            items += [UiElement(m, "Text") for m in self.messages.get(self.opened, [])]
        return items

    def invoke(self, element: UiElement) -> None:
        if element.name == self.stop_on:
            raise EmergencyStop
        super().invoke(element)
        if element.role == "ListItem":
            self.opened = element.name
            self.selected_name = element.name


def _window(ui: FakeTeams) -> WindowInfo:
    return WindowInfo(title=TEAMS)


def test_le_so_os_chats_nao_lidos_e_volta_ao_chat_que_estava_aberto() -> None:
    ui = FakeTeams(
        rows=[BIA, CARLOS, ANA],
        messages={BIA: ["oi", "chego logo"], ANA: ["bom dia"], CARLOS: ["nao deve ler"]},
        selected=CARLOS,
    )

    resultado = read_unread_chats(ui, _window(ui), InputGuard())

    assert resultado == [
        ChatMessages(chat="Bia Ribeiro", messages=("oi", "chego logo")),
        ChatMessages(chat="Ana Souza", messages=("bom dia",)),
    ]
    assert ui.invoked == [BIA, ANA, CARLOS]  # Carlos só é aberto para voltar a ele
    assert ui.selected_name == CARLOS


def test_teto_de_mensagens_pega_as_mais_recentes() -> None:
    ui = FakeTeams(
        rows=[BIA, ANA],
        messages={BIA: ["b1", "b2"], ANA: ["a1", "a2", "a3"]},
        selected=CARLOS,
    )

    resultado = read_unread_chats(ui, _window(ui), InputGuard(), limit=3)

    assert resultado == [
        ChatMessages(chat="Bia Ribeiro", messages=("b1", "b2")),
        ChatMessages(chat="Ana Souza", messages=("a3",)),
    ]


def test_sem_chat_nao_lido_nao_abre_nada_e_nao_inventa() -> None:
    ui = FakeTeams(rows=[CARLOS], messages={CARLOS: ["x"]}, selected=CARLOS)

    assert read_unread_chats(ui, _window(ui), InputGuard()) == []
    assert ui.invoked == [CARLOS]  # só o retorno à tela anterior


def test_janela_sem_estrutura_de_chat_avisa_e_nao_inventa() -> None:
    ui = FakeUi({TEAMS: [UiElement("Algo", "Pane")]})

    try:
        read_unread_chats(ui, _window(ui), InputGuard())
    except ToolError as erro:
        assert str(erro) == UNREADABLE
    else:  # pragma: no cover - o teste falharia se nada fosse recusado
        raise AssertionError("deveria recusar a janela sem estrutura de chat")


def test_parada_de_emergencia_interrompe_a_leitura() -> None:
    ui = FakeTeams(
        rows=[BIA, ANA],
        messages={BIA: ["oi"], ANA: ["bom dia"]},
        selected=CARLOS,
        stop_on=ANA,
    )
    guard = InputGuard()

    try:
        read_unread_chats(ui, _window(ui), guard)
    except ToolError as erro:
        assert "interrompidas" in str(erro)
    else:  # pragma: no cover
        raise AssertionError("a parada deveria interromper a leitura")
    assert guard.stopped is True
    assert "Ana Souza, não lida" not in ui.invoked  # o chat da parada nem foi aberto
