"""WhatsApp Desktop pela janela do app: `whatsapp_send` e `whatsapp_answer`.

`whatsapp_send` procura o contato na busca do WhatsApp, escolhe o resultado (com escolha na tela
se houver vários), abre a conversa, digita o texto e aperta Enter. Se a caixa de mensagem já
tem texto (rascunho seu), para e avisa, para não misturar. Os dois pedem confirmação na tela
(decisão F8-T01); o Enter só sai depois dela, porque a ferramenta só roda depois de confirmada.

`whatsapp_answer` atende ou recusa a chamada recebida pelos botões da janela. Nunca digita
número nem guarda contato: o Jarbas só usa o nome que aparece na busca do próprio app.

Os nomes dos elementos estão em português e inglês e não foram conferidos no WhatsApp atual:
a checagem é a F8-T11, no Windows real.
"""

from jarbas.tools.contacts import Chooser, Contact, resolve_contact
from jarbas.tools.desktop_open import fold_text
from jarbas.tools.input import InputControl
from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.windows_ui import UiBackend, UiElement, WindowInfo, find_window

WHATSAPP_TITLE = "whatsapp"
SEARCH_NAMES = ("pesquis", "search")
MESSAGE_NAMES = ("digite uma mensagem", "type a message")
RESULT_ROLE = "ListItem"
ANSWER_NAMES = ("atender", "answer")
DECLINE_NAMES = ("recusar", "decline")
MAX_MESSAGE_CHARS = 1000
SETTLE_SECONDS = 1.0
NOT_OPEN = "Não encontrei o WhatsApp Desktop aberto."


def _window(ui: UiBackend) -> WindowInfo:
    window = find_window(ui, WHATSAPP_TITLE)
    if window is None:
        raise ToolError(NOT_OPEN)
    return window


def _find_edit(elements: list[UiElement], words: tuple[str, ...], what: str) -> UiElement:
    for element in elements:
        name = fold_text(element.name)
        if element.role == "Edit" and any(word in name for word in words):
            return element
    raise ToolError(f"Não encontrei {what} no WhatsApp.")


def _button(elements: list[UiElement], words: tuple[str, ...]) -> UiElement | None:
    for element in elements:
        if any(word in fold_text(element.name) for word in words):
            return element
    return None


def build_whatsapp_tools(
    registry: ToolRegistry,
    ui: UiBackend,
    control: InputControl,
    *,
    chooser: Chooser | None = None,
) -> ToolRegistry:
    """Registra `whatsapp_send` e `whatsapp_answer`, ambos com confirmação na tela."""

    def whatsapp_send(contact: str, text: str) -> str:
        """Envia uma mensagem de texto no WhatsApp Desktop para um contato."""
        if not text.strip():
            raise ToolError("mensagem vazia")
        if len(text) > MAX_MESSAGE_CHARS:
            raise ToolError(f"mensagem acima de {MAX_MESSAGE_CHARS} caracteres")
        window = _window(ui)
        ui.focus_window(window.handle)
        box = _find_edit(ui.elements(window.handle), SEARCH_NAMES, "a busca")
        ui.focus_element(box.handle)
        control.run(lambda b: b.press(["ctrl", "a"]))
        control.run(lambda b: b.write(contact))
        ui.pause(SETTLE_SECONDS)

        results = [e for e in ui.elements(window.handle) if e.role == RESULT_ROLE]
        chosen = resolve_contact(contact, [Contact(name=e.name) for e in results], chooser)
        picked = next(e for e in results if e.name == chosen.name)
        ui.invoke_element(picked.handle)
        ui.pause(SETTLE_SECONDS)

        message = _find_edit(ui.elements(window.handle), MESSAGE_NAMES, "a caixa de mensagem")
        if message.text.strip():
            raise ToolError("a conversa tem um rascunho; não enviei para não misturar")
        ui.focus_element(message.handle)
        control.run(lambda b: b.write(text))
        control.run(lambda b: b.press(["enter"]))
        return f"mensagem enviada para {chosen.name}"

    def whatsapp_answer(accept: bool) -> str:
        """Atende ou recusa a chamada recebida no WhatsApp Desktop."""
        window = _window(ui)
        ui.focus_window(window.handle)
        words = ANSWER_NAMES if accept else DECLINE_NAMES
        button = _button(ui.elements(window.handle), words)
        if button is None:
            raise ToolError("não há chamada do WhatsApp para atender ou recusar")
        ui.invoke_element(button.handle)
        return "chamada atendida" if accept else "chamada recusada"

    registry.add(
        whatsapp_send,
        "Envia uma mensagem no WhatsApp Desktop para um contato.",
        confirms=True,
        params={"contact": "Nome do contato no WhatsApp", "text": "Texto da mensagem"},
    )
    registry.add(
        whatsapp_answer,
        "Atende (accept=true) ou recusa uma chamada do WhatsApp.",
        confirms=True,
        params={"accept": "true para atender, false para recusar"},
    )
    return registry
