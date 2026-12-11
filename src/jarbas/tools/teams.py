"""Teams: ligar para uma pessoa e encerrar a ligação, por automação de janela (F8-T07).

- `teams_call(contact, video)`: procura o nome na busca do Teams (a própria janela), mostra
  o nome como o app exibe e só liga depois do Sim. Mais de um resultado: pede o nome completo.
- `teams_hang_up()`: foca a janela do Teams e aperta o atalho de encerrar.

Os nomes dos botões e o atalho de encerrar são os do Teams em pt-BR e não foram conferidos
ainda; a checagem manual (F8-T11) confirma. Nenhum número de telefone ou e-mail é lido.
"""

import re
from dataclasses import dataclass
from functools import partial

from jarbas.tools.input import InputBackend, InputGuard, run_guarded
from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.text import fold
from jarbas.tools.windows_ui import (
    UiBackend,
    WindowInfo,
    find_element,
    find_window,
    search_app,
)

TEAMS_WINDOW = "Microsoft Teams"
SEARCH_BOX = "Pesquisar"
AUDIO_BUTTON = "Chamada de áudio"
VIDEO_BUTTON = "Chamada de vídeo"
# Atalho de encerrar chamada do Teams (Ctrl+Shift+H); fixo no código, nunca vem do motor.
HANG_UP_KEYS = ("ctrl", "shift", "h")
CLOSED_TO_CALL = "Abra o Teams para eu ligar."
CLOSED_TO_HANG_UP = "Abra o Teams para eu encerrar a ligação."
CLOSED_TO_READ = "Abra o Teams para eu ler as mensagens."
# Parte do nome de um chat não lido (conferir na checagem manual; ver a spec).
UNREAD_HINT = "não lida"
MAX_TEAMS_MESSAGES = 50
UNREADABLE = "Não consegui ler o Teams: a janela não tem a estrutura esperada."


def _teams(ui: UiBackend, closed_message: str) -> WindowInfo:
    try:
        return find_window(ui, TEAMS_WINDOW)
    except ToolError as exc:
        raise ToolError(closed_message) from exc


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
        name = search_app(ui, window, SEARCH_BOX, contact, "Teams")
        return {"para": name, "ligação": "vídeo" if video else "áudio"}

    def teams_call(contact: str, video: bool = False) -> str:
        """Liga para uma pessoa no Teams, por áudio ou vídeo (procura pelo nome)."""
        window = _teams(ui, CLOSED_TO_CALL)
        name = search_app(ui, window, SEARCH_BOX, contact, "Teams")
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


@dataclass(frozen=True)
class ChatMessages:
    """Um chat não lido e as mensagens visíveis dele (texto, sem anexos)."""

    chat: str
    messages: tuple[str, ...]


def _chat_name(raw: str) -> str:
    return re.sub(r",?\s*" + UNREAD_HINT, "", raw, flags=re.IGNORECASE).strip()


def read_unread_chats(
    ui: UiBackend,
    window: WindowInfo,
    state: InputGuard,
    limit: int = MAX_TEAMS_MESSAGES,
) -> list[ChatMessages]:
    """Abre cada chat não lido, lê as mensagens e volta para o chat que estava aberto.

    Os chats abertos ficam lidos no Teams (decisão do usuário). Se a janela não tiver itens de
    chat, não há o que ler: `ToolError` com a mensagem de estrutura, sem inventar conteúdo.
    A parada de emergência interrompe a leitura.
    """
    rows = [e for e in ui.elements(window) if e.role == "ListItem"]
    if not rows:
        raise ToolError(UNREADABLE)
    previous = ui.selected(window)
    unread = [e for e in rows if fold(UNREAD_HINT) in fold(e.name)]
    chat_names = {fold(_chat_name(e.name)) for e in rows}
    results: list[ChatMessages] = []
    budget = limit
    for row in unread:
        if budget <= 0:
            break
        run_guarded(state, partial(ui.invoke, row))
        texts = [
            e.name.strip()
            for e in ui.elements(window)
            if e.role == "Text" and e.name.strip() and fold(e.name.strip()) not in chat_names
        ]
        shown = tuple(texts[-budget:])
        budget -= len(shown)
        results.append(ChatMessages(chat=_chat_name(row.name), messages=shown))
    if previous is not None:
        run_guarded(state, lambda: ui.invoke(previous))
    return results
