"""Controlador da observação: liga o botão, o indicador e os comandos de texto e voz à sessão.

A tela só lê o estado (`active`, `indicator`) e pede ações por slots. A regra de gravação fica
em `ObservationSession`, não aqui.
"""

from PySide6.QtCore import Property, QObject, Signal, Slot

from jarbas.observe.collectors.jarbas_history import JarbasHistoryCollector
from jarbas.observe.commands import ObserveCommand, parse_observe_command
from jarbas.observe.session import ObservationSession

STARTED_REPLY = "Observação ligada. Diga 'pare de observar' ou use o botão para desligar."
ALREADY_ON_REPLY = "A observação já está ligada."
STOPPED_REPLY = "Observação desligada. Os dados já observados ficam guardados até você apagá-los."
ALREADY_OFF_REPLY = "A observação já estava desligada."


class ObserveController(QObject):
    changed = Signal()

    def __init__(
        self,
        session: ObservationSession,
        parent: QObject | None = None,
        history: JarbasHistoryCollector | None = None,
    ) -> None:
        super().__init__(parent)
        self._session = session
        self._history = history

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
        self.changed.emit()

    def handle_text(self, text: str) -> str | None:
        """Frase de texto ou de voz: devolve a resposta se for comando de observação.

        Devolve None para qualquer outra frase, que segue para o motor como conversa comum.
        """
        command = parse_observe_command(text)
        if command is None:
            if self._history is not None:
                self._history.record_message()
            return None
        if command is ObserveCommand.START:
            reply = STARTED_REPLY if self._session.start() else ALREADY_ON_REPLY
        else:
            reply = STOPPED_REPLY if self._session.stop() else ALREADY_OFF_REPLY
        self.changed.emit()
        return reply
