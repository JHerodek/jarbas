"""Teams: ligar para uma pessoa e encerrar a ligação, por automação de janela (F8-T07).

- `teams_call(contact, video)`: procura o nome na busca do Teams (a própria janela), mostra
  o nome como o app exibe e só liga depois do Sim. Mais de um resultado: pede o nome completo.
- `teams_hang_up()`: foca a janela do Teams e aperta o atalho de encerrar.

Os nomes dos botões e o atalho de encerrar são os do Teams em pt-BR e não foram conferidos
ainda; a checagem manual (F8-T11) confirma. Nenhum número de telefone ou e-mail é lido.
"""

from jarbas.tools.contacts import match_names
from jarbas.tools.input import InputBackend, InputGuard, run_guarded
from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.windows_ui import (
    UiBackend,
    WindowInfo,
    find_element,
    find_window,
    search_and_list,
)

TEAMS_WINDOW = "Microsoft Teams"
SEARCH_BOX = "Pesquisar"
AUDIO_BUTTON = "Chamada de áudio"
VIDEO_BUTTON = "Chamada de vídeo"
# Atalho de encerrar chamada do Teams (Ctrl+Shift+H); fixo no código, nunca vem do motor.
HANG_UP_KEYS = ("ctrl", "shift", "h")
CLOSED_TO_CALL = "Abra o Teams para eu ligar."
CLOSED_TO_HANG_UP = "Abra o Teams para eu encerrar a ligação."


def _teams(ui: UiBackend, closed_message: str) -> WindowInfo:
    try:
        return find_window(ui, TEAMS_WINDOW)
    except ToolError as exc:
        raise ToolError(closed_message) from exc


def _shown_name(ui: UiBackend, window: WindowInfo, contact: str) -> str:
    """Busca a pessoa na caixa do Teams e devolve o nome como o app mostra."""
    names = search_and_list(ui, window, SEARCH_BOX, contact)
    matches = match_names(names, contact)
    if not matches:
        raise ToolError(f"não achei {contact.strip()} no Teams")
    if len(matches) > 1:
        raise ToolError(
            f"há mais de um resultado para {contact.strip()} no Teams; diga o nome completo"
        )
    return matches[0]


def build_teams_tools(
    registry: ToolRegistry,
    ui: UiBackend,
    device: InputBackend,
    guard: InputGuard | None = None,
) -> ToolRegistry:
    """Registra `teams_call` e `teams_hang_up`, ambas com confirmação na tela."""
    state = guard if guard is not None else InputGuard()

    def preview_call(contact: str, video: bool = False) -> dict[str, str]:
        window = _teams(ui, CLOSED_TO_CALL)
        name = _shown_name(ui, window, contact)
        return {"para": name, "ligação": "vídeo" if video else "áudio"}

    def teams_call(contact: str, video: bool = False) -> str:
        """Liga para uma pessoa no Teams, por áudio ou vídeo (procura pelo nome)."""
        window = _teams(ui, CLOSED_TO_CALL)
        name = _shown_name(ui, window, contact)
        chat = find_element(ui, window, name, role="ListItem")
        run_guarded(state, lambda: ui.invoke(chat))
        button = VIDEO_BUTTON if video else AUDIO_BUTTON
        call = find_element(ui, window, button, role="Button")
        run_guarded(state, lambda: ui.invoke(call))
        return f"Liguei para {name}."

    def teams_hang_up() -> str:
        """Encerra a ligação atual do Teams, pelo atalho do próprio app."""
        window = _teams(ui, CLOSED_TO_HANG_UP)
        ui.focus(window)
        run_guarded(state, lambda: device.hotkey(HANG_UP_KEYS))
        return "Pedi para encerrar a ligação do Teams."

    registry.add(
        teams_call,
        "Liga para uma pessoa no Teams (procura pelo nome), por áudio ou vídeo.",
        confirms=True,
        preview=preview_call,
    )
    registry.add(
        teams_hang_up,
        "Encerra a ligação atual do Teams.",
        confirms=True,
    )
    return registry
