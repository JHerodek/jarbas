"""Controlador do chat: liga a tela (QML) ao motor, sem bloquear a interface.

O envio roda como tarefa asyncio no loop integrado ao Qt (qasync). A tela recebe
as mensagens pela propriedade `messages` e atualiza a cada pedaço de texto.
"""

import asyncio
from typing import Any

from PySide6.QtCore import Property, QObject, Signal, Slot

from jarbas.engines.base import Done, Engine, EngineError, EngineQuotaExceeded, Message, TextDelta

QUOTA_MESSAGE = "O motor principal atingiu o limite de uso. Não há motor reserva nesta versão."


class ChatController(QObject):
    messagesChanged = Signal()
    busyChanged = Signal()

    def __init__(self, engine: Engine, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._engine = engine
        self._messages: list[dict[str, Any]] = []
        self._busy = False
        self.last_task: asyncio.Task[None] | None = None

    @Property(list, notify=messagesChanged)
    def messages(self) -> list[dict[str, Any]]:
        return list(self._messages)

    @Property(bool, notify=busyChanged)
    def busy(self) -> bool:
        return self._busy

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
        self._append("assistant", "")
        self._set_busy(True)
        try:
            async for event in self._engine.reply(history, []):
                if isinstance(event, TextDelta):
                    self._append_to_last_assistant(event.text)
                elif isinstance(event, Done):
                    break
        except EngineQuotaExceeded:
            self._replace_last_assistant(QUOTA_MESSAGE)
        except EngineError as exc:
            self._replace_last_assistant(f"Não consegui responder agora: {exc}")
        finally:
            self._set_busy(False)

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
