"""WhatsApp Desktop: mandar mensagem e atender ou recusar chamada, por automação de janela (F8-T08).

- `whatsapp_send(contact, text)`: procura o nome na busca do WhatsApp, abre a conversa e mostra
  o nome e o texto na tela. Se a caixa de mensagem já tiver texto (rascunho seu), para e avisa.
  Depois do Sim, digita o texto e só então aperta Enter.
- `whatsapp_answer(accept)`: clica em Atender ou Recusar na janela de chamada. Sem chamada,
  diz que não há chamada e não clica em nada.

Os nomes da busca, da caixa de mensagem e dos botões são os do WhatsApp Desktop em pt-BR e
ainda não foram conferidos; a checagem manual (F8-T11) confirma. Nenhum número é lido.
"""

from jarbas.tools.input import MAX_TEXT_LENGTH, InputBackend, InputGuard, run_guarded
from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.windows_ui import (
    UiBackend,
    UiElement,
    WindowInfo,
    find_element,
    find_window,
    search_app,
)

WHATSAPP_WINDOW = "WhatsApp"
SEARCH_BOX = "Pesquisar"
COMPOSE_BOX = "Digite uma mensagem"
ANSWER_BUTTON = "Atender"
DECLINE_BUTTON = "Recusar"
SEND_KEYS = ("enter",)
PREVIEW_TEXT_LIMIT = 500
CLOSED_TO_SEND = "Abra o WhatsApp para eu mandar a mensagem."
CLOSED_TO_ANSWER = "Abra o WhatsApp para eu atender a chamada."
DRAFT_FOUND = "Já há um texto escrito na conversa; não vou misturar com ele."
NO_CALL = "Não há chamada do WhatsApp para atender ou recusar."


def _whatsapp(ui: UiBackend, closed_message: str) -> WindowInfo:
    try:
        return find_window(ui, WHATSAPP_WINDOW)
    except ToolError as exc:
        raise ToolError(closed_message) from exc


def _check_text(text: str) -> str:
    if not text.strip():
        raise ToolError("diga o texto da mensagem")
    if len(text) > MAX_TEXT_LENGTH:
        raise ToolError(f"texto longo demais: o limite é {MAX_TEXT_LENGTH} caracteres")
    return text


def build_whatsapp_tools(
    registry: ToolRegistry,
    ui: UiBackend,
    device: InputBackend,
    guard: InputGuard | None = None,
) -> ToolRegistry:
    """Registra `whatsapp_send` e `whatsapp_answer`, ambas com confirmação na tela."""
    state = guard if guard is not None else InputGuard()

    def open_chat(window: WindowInfo, contact: str) -> tuple[str, UiElement]:
        """Abre a conversa do contato e devolve o nome como o app mostra e a caixa de texto."""
        name = search_app(ui, window, SEARCH_BOX, contact, "WhatsApp")
        chat = find_element(ui, window, name, role="ListItem")
        run_guarded(state, lambda: ui.invoke(chat))
        compose = find_element(ui, window, COMPOSE_BOX, role="Edit")
        if ui.read_text(compose).strip():
            raise ToolError(DRAFT_FOUND)
        return name, compose

    def preview_send(contact: str, text: str) -> dict[str, str]:
        window = _whatsapp(ui, CLOSED_TO_SEND)
        name, _ = open_chat(window, contact)
        return {"para": name, "mensagem": _check_text(text)[:PREVIEW_TEXT_LIMIT]}

    def whatsapp_send(contact: str, text: str) -> str:
        """Manda uma mensagem no WhatsApp para um contato (procura pelo nome)."""
        message = _check_text(text)
        window = _whatsapp(ui, CLOSED_TO_SEND)
        name, compose = open_chat(window, contact)
        run_guarded(state, lambda: ui.invoke(compose))
        run_guarded(state, lambda: device.write(message))
        run_guarded(state, lambda: device.hotkey(SEND_KEYS))
        return f"Mensagem enviada para {name}."

    def preview_answer(accept: bool) -> dict[str, str]:
        return {"ação": "atender a chamada" if accept else "recusar a chamada"}

    def whatsapp_answer(accept: bool) -> str:
        """Atende (accept=true) ou recusa (accept=false) a chamada recebida no WhatsApp."""
        window = _whatsapp(ui, CLOSED_TO_ANSWER)
        label = ANSWER_BUTTON if accept else DECLINE_BUTTON
        try:
            button = find_element(ui, window, label, role="Button")
        except ToolError as exc:
            raise ToolError(NO_CALL) from exc
        run_guarded(state, lambda: ui.invoke(button))
        return "Atendi a chamada do WhatsApp." if accept else "Recusei a chamada do WhatsApp."

    registry.add(
        whatsapp_send,
        "Manda uma mensagem no WhatsApp para um contato (procura pelo nome).",
        confirms=True,
        preview=preview_send,
    )
    registry.add(
        whatsapp_answer,
        "Atende (accept=true) ou recusa (accept=false) uma chamada recebida no WhatsApp.",
        confirms=True,
        preview=preview_answer,
    )
    return registry
