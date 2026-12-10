"""Controlador da observação: botão, indicador, fontes escolhidas, avisos e comandos.

A tela só lê o estado (`active`, `indicator`, `notice`) e pede ações por slots. A regra de
gravação fica em `ObservationSession`; o laço que roda os coletores fica em `ObservationRunner`.
Sugestões passam pelo resumo agregado (`observe/suggest.py`).
"""

import asyncio
from pathlib import Path
from typing import Any

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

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
from jarbas.observe.runner import ObservationRunner
from jarbas.observe.session import DEFAULT_SOURCES, SOURCES, ObservationSession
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
PULSE_MS = 1000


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
        runner: ObservationRunner | None = None,
    ) -> None:
        super().__init__(parent)
        self._session = session
        self._repository = repository
        self._history = history
        self._engine = engine
        self._automations = automations
        self._runner = runner
        self._last_suggestion = ""
        self._notice = ""
        self._ticking = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._pulse)
        if runner is not None:
            self._timer.start(PULSE_MS)

    @Property(bool, notify=changed)
    def active(self) -> bool:
        return self._session.active

    @Property(str, notify=changed)
    def indicator(self) -> str:
        return self._session.indicator()

    @Property(str, notify=changed)
    def notice(self) -> str:
        """Aviso recente do laço (ex.: pasta que parou de ser observada); vazio se não há."""
        return self._notice

    @Property(list, constant=True)
    def allowedFolders(self) -> list[str]:
        """Pastas permitidas da configuração: só elas aparecem para escolher."""
        if self._runner is None:
            return []
        return [str(p) for p in self._runner.allowed_folders]

    @Property(list, constant=True)
    def sourceIds(self) -> list[str]:
        return list(SOURCES)

    @Slot(list, list)
    def startWith(self, sources: list[Any], folders: list[Any]) -> None:
        """Liga a observação com as fontes e pastas escolhidas na tela."""
        chosen = frozenset(str(s) for s in sources)
        if not chosen:
            return
        picked = tuple(Path(str(f)) for f in folders)
        if self._session.start(chosen, picked):
            self._begin()
        self.changed.emit()

    @Slot()
    def toggle(self) -> None:
        """Botão: desliga se estiver ligada; se estiver desligada, liga só o histórico."""
        if self._session.active:
            asyncio.ensure_future(self._stop())
        else:
            self.startWith(list(DEFAULT_SOURCES), [])

    @Slot()
    def clearAll(self) -> None:
        if self._runner is not None:
            self._runner.abort()
        self._session.clear_all()
        self._last_suggestion = ""
        self._notice = ""
        self.changed.emit()

    async def handle_text(self, text: str) -> str | None:
        """Frase de texto ou de voz: devolve a resposta se for pedido da observação.

        Devolve None para qualquer outra frase, que segue para o motor como conversa comum.
        """
        command = parse_observe_command(text)
        if command is not None:
            return await self._observe(command)
        request = parse_automation_request(text)
        if request is not None:
            return await self._automation(request)
        if self._history is not None:
            self._history.record_message()
        return None

    async def _observe(self, command: ObserveCommand) -> str:
        if command is ObserveCommand.START:
            if self._session.active:
                reply = ALREADY_ON_REPLY
            else:
                self._session.start(DEFAULT_SOURCES)
                self._begin()
                reply = STARTED_REPLY
        else:
            if not self._session.active:
                reply = ALREADY_OFF_REPLY
            else:
                await self._stop()
                reply = STOPPED_REPLY
        self.changed.emit()
        return reply

    def shutdown(self) -> None:
        """App fechando: grava o que falta e fecha a sessão, sem depender do loop asyncio."""
        self._timer.stop()
        if not self._session.active:
            return
        if self._runner is not None:
            self._runner.finish_now()
        self._session.stop()

    def _begin(self) -> None:
        if self._runner is not None:
            self._runner.begin()

    async def _stop(self) -> None:
        """Grava o que falta com a sessão ainda ligada, e só depois desliga."""
        if self._runner is not None:
            await self._runner.flush_and_end()
        self._session.stop()
        self.changed.emit()

    def _pulse(self) -> None:
        if self._runner is None or self._ticking:
            return
        self._ticking = True
        asyncio.ensure_future(self._tick_once())

    async def _tick_once(self) -> None:
        try:
            if self._runner is None:
                return
            await self._runner.tick()
            notices = self._runner.pop_notices()
            if notices:
                self._notice = " ".join(notices)
                self.changed.emit()
        finally:
            self._ticking = False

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
