from datetime import datetime, timedelta

from jarbas.tools.basic import build_basic_tools
from jarbas.tools.registry import ToolRegistry
from jarbas.widgets.clock import ClockWidget, format_date, format_time


class SimulatedClock:
    def __init__(self, moment: datetime) -> None:
        self.moment = moment

    def __call__(self) -> datetime:
        return self.moment

    def advance(self, seconds: int) -> None:
        self.moment = self.moment + timedelta(seconds=seconds)


def test_mostra_hora_e_data_em_portugues() -> None:
    moment = datetime(2026, 12, 10, 15, 42, 7)
    widget = ClockWidget(SimulatedClock(moment))

    widget.open()
    widget.close()

    assert widget.time_text == "15:42"
    assert widget.date_text == "quinta-feira, 10 de dezembro"


def test_formatacao_de_dia_e_mes() -> None:
    assert format_time(datetime(2026, 1, 5, 9, 3)) == "09:03"
    assert format_date(datetime(2026, 1, 5)) == "segunda-feira, 5 de janeiro"


def test_atualiza_a_cada_segundo(qapp: object) -> None:
    clock = SimulatedClock(datetime(2026, 12, 10, 15, 42, 0))
    widget = ClockWidget(clock)
    widget.open()
    assert widget.time_text == "15:42"

    clock.advance(60)
    widget.refresh()

    assert widget.time_text == "15:43"
    widget.close()


def test_fechar_para_a_atualizacao(qapp: object) -> None:
    widget = ClockWidget(SimulatedClock(datetime(2026, 12, 10, 15, 42, 0)))
    widget.open()
    assert widget.running

    widget.close()

    assert not widget.running


def test_hora_do_cartao_e_a_do_get_time() -> None:
    clock = SimulatedClock(datetime(2026, 12, 10, 8, 5, 0))
    registry = build_basic_tools(ToolRegistry(), now=clock)
    widget = ClockWidget(clock)

    widget.open()
    widget.close()

    assert registry.call("get_time", {}) == widget.time_text == "08:05"
