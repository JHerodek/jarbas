"""Relógio do painel (specs/widgets/clock/spec.md).

Usa a mesma fonte de hora (`now`) da ferramenta `get_time`, para que o cartão e a
resposta de voz nunca divirjam. Nomes de dias e meses ficam fixos em pt-BR, sem depender
da localidade do sistema.
"""

from collections.abc import Callable
from datetime import datetime

from PySide6.QtCore import QTimer

from jarbas.widgets.base import Widget

WEEKDAYS = (
    "segunda-feira",
    "terça-feira",
    "quarta-feira",
    "quinta-feira",
    "sexta-feira",
    "sábado",
    "domingo",
)
MONTHS = (
    "janeiro",
    "fevereiro",
    "março",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
)


def format_time(moment: datetime) -> str:
    return moment.strftime("%H:%M")


def format_date(moment: datetime) -> str:
    """Data por extenso em pt-BR, por exemplo 'quinta-feira, 10 de dezembro'."""
    return f"{WEEKDAYS[moment.weekday()]}, {moment.day} de {MONTHS[moment.month - 1]}"


class ClockWidget(Widget):
    widget_id = "relogio"
    title = "Relógio"
    width = 240
    height = 140

    def __init__(self, now: Callable[[], datetime]) -> None:
        self._now = now
        self._timer = QTimer()
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self.refresh)
        self.time_text = ""
        self.date_text = ""

    def refresh(self) -> None:
        moment = self._now()
        self.time_text = format_time(moment)
        self.date_text = format_date(moment)

    def open(self) -> None:
        self.refresh()
        self._timer.start()

    def close(self) -> None:
        self._timer.stop()

    @property
    def running(self) -> bool:
        return self._timer.isActive()
