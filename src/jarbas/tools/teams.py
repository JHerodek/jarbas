"""Teams pela janela do app: `teams_call` (áudio ou vídeo) e `teams_hang_up`.

`teams_call` procura o nome na busca do Teams, escolhe o resultado (com escolha na tela se houver
vários), abre o chat e aciona o botão de chamada. `teams_hang_up` manda o atalho de encerrar
para a janela do Teams. Os dois pedem confirmação na tela (decisão F8-T01).

Os nomes dos elementos (busca, resultados, botões de chamada) estão em português e inglês e
não foram conferidos no Teams atual: a checagem é a F8-T11, no Windows real.
"""

from jarbas.tools.contacts import Chooser, Contact, resolve_contact
from jarbas.tools.desktop_open import fold_text
from jarbas.tools.input import InputControl
from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.windows_ui import UiBackend, UiElement, WindowInfo, find_window

TEAMS_TITLE = "teams"
SEARCH_NAMES = ("pesquis", "search")
RESULT_ROLE = "ListItem"
AUDIO_NAMES = ("chamada de audio", "audio call")
VIDEO_NAMES = ("chamada de video", "video call")
SETTLE_SECONDS = 1.0
HANG_UP_KEYS = ["ctrl", "shift", "h"]
NOT_OPEN = "Não encontrei o Teams aberto."


def _teams_window(ui: UiBackend) -> WindowInfo:
    window = find_window(ui, TEAMS_TITLE)
    if window is None:
        raise ToolError(NOT_OPEN)
    return window


def _search_box(elements: list[UiElement]) -> UiElement:
    for element in elements:
        name = fold_text(element.name)
        if element.role == "Edit" and any(word in name for word in SEARCH_NAMES):
            return element
    raise ToolError("Não encontrei a busca do Teams.")


def _call_button(elements: list[UiElement], video: bool) -> UiElement:
    wanted = VIDEO_NAMES if video else AUDIO_NAMES
    for element in elements:
        name = fold_text(element.name)
        if any(word in name for word in wanted):
            return element
    kind = "de vídeo" if video else "de áudio"
    raise ToolError(f"Não achei o botão de chamada {kind} no Teams.")


def build_teams_tools(
    registry: ToolRegistry,
    ui: UiBackend,
    control: InputControl,
    *,
    chooser: Chooser | None = None,
) -> ToolRegistry:
    """Registra `teams_call` e `teams_hang_up`, ambos com confirmação na tela."""

    def teams_call(contact: str, video: bool = False) -> str:
        """Liga para um contato no Teams, em áudio ou, com video=true, em vídeo."""
        window = _teams_window(ui)
        ui.focus_window(window.handle)
        box = _search_box(ui.elements(window.handle))
        ui.focus_element(box.handle)
        control.run(lambda b: b.press(["ctrl", "a"]))
        control.run(lambda b: b.write(contact))
        ui.pause(SETTLE_SECONDS)

        results = [e for e in ui.elements(window.handle) if e.role == RESULT_ROLE]
        chosen = resolve_contact(contact, [Contact(name=e.name) for e in results], chooser)
        picked = next(e for e in results if e.name == chosen.name)
        ui.invoke_element(picked.handle)
        ui.pause(SETTLE_SECONDS)

        button = _call_button(ui.elements(window.handle), video)
        ui.invoke_element(button.handle)
        kind = "de vídeo" if video else "de áudio"
        return f"chamada {kind} iniciada com {chosen.name}"

    def teams_hang_up() -> str:
        """Encerra a ligação atual no Teams, pelo atalho de encerrar."""
        window = _teams_window(ui)
        ui.focus_window(window.handle)
        control.run(lambda b: b.press(HANG_UP_KEYS))
        return "pedi para encerrar a ligação no Teams"

    registry.add(
        teams_call,
        "Liga para um contato no Teams, em áudio ou vídeo.",
        confirms=True,
        params={
            "contact": "Nome do contato, ex.: Maria Silva",
            "video": "true para chamada de vídeo. Opcional; padrão áudio.",
        },
    )
    registry.add(teams_hang_up, "Encerra a ligação atual no Teams.", confirms=True)
    return registry
