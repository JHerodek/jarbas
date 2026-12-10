"""Controlador da observação: liga o botão, o indicador, os comandos e as sugestões.

A tela só lê o estado (`active`, `indicator`) e pede ações por slots. A regra de gravação fica
em `ObservationSession`, não aqui. Sugestões passam pelo resumo agregado (`observe/suggest.py`).
"""

from PySide6.QtCore import Property, QObject, Signal, Slot

from jarbas.automations.model import AutomationRepository
from jarbas.engines.base import Engine, EngineError
from jarbas.observe.aggregate import summarize
from jarbas.observe.collectors.jarbas_history import JarbasHistoryCollector
from jarbas.observe.commands import (
    AutomationRequest,
    ObserveCommand,
    parse_automation_request,
    parse_observe_command,
)
from jarbas.observe.session import ObservationSession
from jarbas.observe.suggest import draft_from_suggestion, suggest
from jarbas.storage.observe_repository import ObserveRepository

STARTED_REPLY = "Observação ligada. Diga 'pare de observar' ou use o botão para desligar."
ALREADY_ON_REPLY = "A observação já está ligada."
STOPPED_REPLY = "Observação desligada. Os dados já observados ficam guardados até você apagá-los."
ALREADY_OFF_REPLY = "A observação já estava desligada."
NO_DATA_REPLY = (
    "Ainda não observei nada para sugerir. Ligue a observação e use o Jarbas por um tempo."
)
NO_SUGGESTION_REPLY = "Peça primeiro o que dá para automatizar, e depois crio o rascunho."
NO_ENGINE_REPLY = "Não há motor disponível para sugerir agora."
NOTHING_NEW_REPLY = "Não tenho sugestões com o que observei até agora."


class ObserveController(QObject):
    changed = Signal()

    def __init__(
        self,
        session: ObservationSession,
        repository: ObserveRepository,
        parent: QObject | None = None,
        history: JarbasHistoryCollector | None = None,
        engine: Engine | None = None,
        automations: AutomationRepository | None = None,
    ) -> None:
        super().__init__(parent)
        self._session = session
        self._repository = repository
        self._history = history
        self._engine = engine
        self._automations = automations
        self._last_suggestion = ""

    @Property(bool, notify=changed)
    def active(self) -> bool:
        return self._session.active

    @Property(str, notify=changed)
    def indicator(self) -> str:
        return self._session.indicator()

    @Slot()
    def toggle(self) -> None:
        if self._session.active:
            self._session.stop()
        else:
            self._session.start()
        self.changed.emit()

    @Slot()
    def clearAll(self) -> None:
        self._session.clear_all()
        self._last_suggestion = ""
        self.changed.emit()

    async def handle_text(self, text: str) -> str | None:
        """Frase de texto ou de voz: devolve a resposta se for pedido da observação.

        Devolve None para qualquer outra frase, que segue para o motor como conversa comum.
        """
        command = parse_observe_command(text)
        if command is not None:
            return self._observe(command)
        request = parse_automation_request(text)
        if request is not None:
            return await self._automation(request)
        if self._history is not None:
            self._history.record_message()
        return None

    def _observe(self, command: ObserveCommand) -> str:
        if command is ObserveCommand.START:
            reply = STARTED_REPLY if self._session.start() else ALREADY_ON_REPLY
        else:
            reply = STOPPED_REPLY if self._session.stop() else ALREADY_OFF_REPLY
        self.changed.emit()
        return reply

    async def _automation(self, request: AutomationRequest) -> str:
        if request is AutomationRequest.CREATE:
            return self._create_draft()
        return await self._suggest()

    async def _suggest(self) -> str:
        if self._engine is None:
            return NO_ENGINE_REPLY
        events = self._repository.events()
        if not events:
            return NO_DATA_REPLY
        try:
            text = await suggest(self._engine, summarize(events))
        except EngineError as exc:
            return f"Não consegui gerar sugestões agora: {exc}"
        self._last_suggestion = text
        return text or NOTHING_NEW_REPLY

    def _create_draft(self) -> str:
        if not self._last_suggestion or self._automations is None:
            return NO_SUGGESTION_REPLY
        automation = draft_from_suggestion(self._automations, self._last_suggestion)
        return (
            f"Criei o rascunho '{automation.name}', desativado. "
            "Aprove-o na tela de automações para ativá-lo."
        )
