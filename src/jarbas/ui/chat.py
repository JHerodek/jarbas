"""Controlador do chat: liga a tela (QML) ao motor, sem bloquear a interface.

O envio roda como tarefa asyncio no loop integrado ao Qt (qasync). A tela recebe
as mensagens pela propriedade `messages` e atualiza a cada pedaço de texto.
"""

import asyncio
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import Property, QObject, Signal, Slot

from jarbas.config import ENGINES
from jarbas.engines.base import Done, Engine, EngineError, EngineQuotaExceeded, Message, TextDelta
from jarbas.engines.router import EngineRouter
from jarbas.storage.chat_repository import ChatRepository
from jarbas.ui.face import item as _face_item  # noqa: F401  (registra NeuralFaceItem em Jarbas.Face)

QUOTA_MESSAGE = "Os motores estão sem cota no momento. Tente de novo mais tarde."
SWITCH_NOTICE = (
    "O Claude está sem cota ou indisponível: esta resposta veio do Gemini (motor reserva)."
)
# O Gemma local só responde quando Claude e Gemini não podem.
# O aviso diz que ele tende a ser pior e mais lento.
GEMMA_SWITCH_NOTICE = (
    "Claude e Gemini estão indisponíveis: esta resposta veio do Gemma local. "
    "Ele tende a responder pior e mais devagar."
)
ENGINE_LABELS = {"claude": "Claude", "gemini": "Gemini", "gemma": "Gemma local"}


class ChatController(QObject):
    messagesChanged = Signal()
    busyChanged = Signal()
    faceStateChanged = Signal()
    engineChanged = Signal()
    noticeChanged = Signal()
    confirmChanged = Signal()

    def __init__(
        self,
        engine: Engine,
        repository: ChatRepository | None = None,
        parent: QObject | None = None,
        low_power: bool = False,
        on_mode_changed: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self._low_power = low_power
        self._face_state = "idle"
        self._engine = engine
        self._repository = repository
        self._on_mode_changed = on_mode_changed
        self._conversation_id: int | None = None
        self._messages: list[dict[str, Any]] = []
        self._busy = False
        self._engine_label = ""
        self._notice = ""
        self._confirm_text = ""
        self._confirm_future: asyncio.Future[bool] | None = None
        self.last_task: asyncio.Task[None] | None = None
        self._refresh_engine_label()

    @Property(list, notify=messagesChanged)
    def messages(self) -> list[dict[str, Any]]:
        return list(self._messages)

    @Property(bool, notify=busyChanged)
    def busy(self) -> bool:
        return self._busy

    @Property(str, notify=faceStateChanged)
    def faceState(self) -> str:
        """Estado do rosto: `thinking` ao enviar, `speaking` na resposta, `idle` ao fim."""
        return self._face_state

    @Property(bool, constant=True)
    def lowPower(self) -> bool:
        """Modo leve do rosto, vindo da configuração."""
        return self._low_power

    @Property(str, notify=engineChanged)
    def engineLabel(self) -> str:
        """Motor que respondeu por último (ou o principal, antes da primeira resposta)."""
        return self._engine_label

    @Property(str, notify=noticeChanged)
    def notice(self) -> str:
        """Aviso da última resposta, por exemplo quando houve troca de motor."""
        return self._notice

    @Property(str, notify=confirmChanged)
    def pendingConfirm(self) -> str:
        """Pedido de confirmação em aberto (vazio quando não há nenhum)."""
        return self._confirm_text

    async def request_confirmation(self, tool_name: str, tool_input: dict[str, Any]) -> bool:
        """Pergunta na tela se o usuário autoriza uma ação. Sem resposta, vale 'não'."""
        if self._confirm_future is not None:
            return False  # só um pedido por vez
        loop = asyncio.get_running_loop()
        self._confirm_future = loop.create_future()
        detail = str(tool_input.get("command") or tool_input.get("file_path") or "")
        self._confirm_text = f"O Claude quer usar {tool_name}: {detail[:200]}"
        self.confirmChanged.emit()
        try:
            return await self._confirm_future
        finally:
            self._confirm_future = None
            self._confirm_text = ""
            self.confirmChanged.emit()

    @Slot(bool)
    def answerConfirmation(self, allowed: bool) -> None:
        """Resposta do usuário ao diálogo de confirmação."""
        if self._confirm_future is not None and not self._confirm_future.done():
            self._confirm_future.set_result(allowed)

    @Property(str, constant=True)
    def engineMode(self) -> str:
        """Modo escolhido: `auto`, `claude` ou `gemini`."""
        return self._engine.mode if isinstance(self._engine, EngineRouter) else ""

    @Slot(str)
    def setEngineMode(self, mode: str) -> None:
        """Muda o modo do roteador e avisa quem grava a configuração."""
        if mode not in ENGINES or not isinstance(self._engine, EngineRouter):
            return
        self._engine.mode = mode  # validado em ENGINES acima
        if self._on_mode_changed is not None:
            self._on_mode_changed(mode)
        self._refresh_engine_label()

    @Slot(str)
    def send(self, text: str) -> None:
        """Ponto de entrada da tela: agenda o envio e retorna na hora."""
        self.last_task = asyncio.ensure_future(self.submit(text))

    async def submit(self, text: str) -> None:
        text = text.strip()
        if not text or self._busy:
            return

        history = [Message(role=m["role"], content=m["content"]) for m in self._messages]
        history.append(Message(role="user", content=text))
        self._append("user", text)
        self._save("user", text)
        self._append("assistant", "")
        self._set_busy(True)
        self._set_notice("")
        self._set_face_state("thinking")
        try:
            async for event in self._engine.reply(history, []):
                if isinstance(event, TextDelta):
                    self._set_face_state("speaking")
                    self._append_to_last_assistant(event.text)
                elif isinstance(event, Done):
                    break
        except EngineQuotaExceeded:
            self._replace_last_assistant(QUOTA_MESSAGE)
        except EngineError as exc:
            self._replace_last_assistant(f"Não consegui responder agora: {exc}")
        finally:
            self._set_face_state("idle")
            self._set_busy(False)
            self._refresh_engine_label()
            if self._switched_to_fallback():
                self._set_notice(self._switch_notice())
            reply = str(self._messages[-1]["content"])
            if reply:
                self._save("assistant", reply)

    def _switch_notice(self) -> str:
        if isinstance(self._engine, EngineRouter) and self._engine.last_engine == "gemma":
            return GEMMA_SWITCH_NOTICE
        return SWITCH_NOTICE

    def _switched_to_fallback(self) -> bool:
        return (
            isinstance(self._engine, EngineRouter)
            and self._engine.last_engine is not None
            and self._engine.last_engine != self._engine.primary.name
            and self._engine.mode == "auto"
        )

    def _refresh_engine_label(self) -> None:
        if isinstance(self._engine, EngineRouter):
            name = self._engine.last_engine or self._engine.primary.name
        else:
            name = self._engine.name
        label = f"Motor: {ENGINE_LABELS.get(name, name)}"
        if label != self._engine_label:
            self._engine_label = label
            self.engineChanged.emit()

    def _set_notice(self, value: str) -> None:
        if self._notice != value:
            self._notice = value
            self.noticeChanged.emit()

    def _save(self, role: str, content: str) -> None:
        """Grava a mensagem no histórico; a conversa é criada na primeira mensagem."""
        if self._repository is None:
            return
        if self._conversation_id is None:
            self._conversation_id = self._repository.create_conversation(content[:60])
        self._repository.add_message(self._conversation_id, role, content)

    def _append(self, role: str, content: str) -> None:
        self._messages.append({"role": role, "content": content})
        self.messagesChanged.emit()

    def _append_to_last_assistant(self, text: str) -> None:
        self._messages[-1]["content"] += text
        self.messagesChanged.emit()

    def _replace_last_assistant(self, text: str) -> None:
        self._messages[-1]["content"] = text
        self.messagesChanged.emit()

    def _set_face_state(self, value: str) -> None:
        if self._face_state != value:
            self._face_state = value
            self.faceStateChanged.emit()

    def _set_busy(self, value: bool) -> None:
        if self._busy != value:
            self._busy = value
            self.busyChanged.emit()
