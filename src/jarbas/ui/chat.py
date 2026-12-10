"""Controlador do chat: liga a tela (QML) ao motor, sem bloquear a interface.

O envio roda como tarefa asyncio no loop integrado ao Qt (qasync). A tela recebe
as mensagens pela propriedade `messages` e atualiza a cada pedaço de texto.
"""

import asyncio
from typing import Any

from PySide6.QtCore import Property, QObject, Signal, Slot

from jarbas.engines.base import Done, Engine, EngineError, EngineQuotaExceeded, Message, TextDelta
from jarbas.storage.chat_repository import ChatRepository

QUOTA_MESSAGE = "O motor principal atingiu o limite de uso. Não há motor reserva nesta versão."


class ChatController(QObject):
    messagesChanged = Signal()
    busyChanged = Signal()
    faceStateChanged = Signal()

    def __init__(
        self,
        engine: Engine,
        repository: ChatRepository | None = None,
        parent: QObject | None = None,
        face_low_power: bool = False,
    ) -> None:
        super().__init__(parent)
        self._engine = engine
        self._face_low_power = face_low_power
        self._repository = repository
        self._conversation_id: int | None = None
        self._messages: list[dict[str, Any]] = []
        self._busy = False
        self._face_state = "idle"
        self.last_task: asyncio.Task[None] | None = None

    @Property(list, notify=messagesChanged)
    def messages(self) -> list[dict[str, Any]]:
        return list(self._messages)

    @Property(bool, notify=busyChanged)
    def busy(self) -> bool:
        return self._busy

    @Property(bool, constant=True)
    def faceLowPower(self) -> bool:
        """Modo leve do rosto, vindo de `low_power` na configuração."""
        return self._face_low_power

    @Property(str, notify=faceStateChanged)
    def faceState(self) -> str:
        """Estado do rosto: idle, thinking (enviado, sem resposta) ou speaking."""
        return self._face_state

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
            reply = str(self._messages[-1]["content"])
            if reply:
                self._save("assistant", reply)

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

    def _set_busy(self, value: bool) -> None:
        if self._busy != value:
            self._busy = value
            self.busyChanged.emit()

    def _set_face_state(self, value: str) -> None:
        if self._face_state != value:
            self._face_state = value
            self.faceStateChanged.emit()
