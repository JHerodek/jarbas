"""`office_online_find`: procura um termo no documento Word, Excel ou PowerPoint online.

O documento precisa estar aberto no navegador. A ferramenta acha a janela pelo título, foca,
aperta `ctrl+f` e digita o termo. Não lê o conteúdo do documento. Não pede confirmação
(decisão F8-T01): é só busca dentro de um documento que o usuário já abriu.
"""

from jarbas.tools.desktop_open import fold_text
from jarbas.tools.input import MAX_TYPE_CHARS, InputControl
from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.windows_ui import UiBackend, WindowInfo

OFFICE_APPS = ("word", "excel", "powerpoint")
BROWSERS = ("chrome", "edge", "firefox", "brave")
NOT_FOUND_MESSAGE = "Não encontrei um documento do Office aberto no navegador."


def find_office_window(ui: UiBackend) -> WindowInfo | None:
    """Janela de navegador cujo título indica Word, Excel ou PowerPoint online."""
    for window in ui.windows():
        title = fold_text(window.title)
        if any(app in title for app in OFFICE_APPS) and any(b in title for b in BROWSERS):
            return window
    return None


def build_office_online_tools(
    registry: ToolRegistry, control: InputControl, ui: UiBackend
) -> ToolRegistry:
    """Registra `office_online_find`, que usa o controle de teclado da F8-T04."""

    def office_online_find(term: str) -> str:
        """Procura o termo dentro do documento Word, Excel ou PowerPoint já aberto no navegador."""
        if not term.strip():
            raise ToolError("termo vazio")
        if len(term) > MAX_TYPE_CHARS:
            raise ToolError(f"termo acima de {MAX_TYPE_CHARS} caracteres")
        window = find_office_window(ui)
        if window is None:
            raise ToolError(NOT_FOUND_MESSAGE)
        ui.focus_window(window.handle)
        control.run(lambda b: b.press(["ctrl", "f"]))
        control.run(lambda b: b.write(term))
        return "busca enviada no documento aberto"

    registry.add(
        office_online_find,
        "Procura o termo dentro do documento Word, Excel ou PowerPoint aberto no navegador.",
        params={"term": "Palavra ou frase a procurar no documento"},
    )
    return registry
