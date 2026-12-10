import asyncio
import contextlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

from jarbas.automations.model import (
    DailySchedule,
    IntervalSchedule,
    MonthlySchedule,
    Schedule,
    ToolStep,
    WeeklySchedule,
)
from jarbas.automations.runner import Origin
from jarbas.automations.scheduler import (
    AutomationScheduler,
    next_occurrence,
    occurrences_between,
)
from jarbas.storage.db import Database

# Fuso fixo (UTC-3) para os testes não dependerem do fuso da máquina.
TZ = timezone(timedelta(hours=-3))
STEPS = (ToolStep("get_time", {}),)


def _at(day: int, hour: int, minute: int = 0, second: int = 0) -> datetime:
    return datetime(2026, 12, day, hour, minute, second, tzinfo=TZ)


class _Relogio:
    def __init__(self, agora: datetime) -> None:
        self.agora = agora

    def __call__(self) -> datetime:
        return self.agora


class _Corredor:
    """Executor falso: só registra o que foi pedido, na ordem."""

    def __init__(self) -> None:
        self.runs: list[tuple[int, Origin]] = []

    async def run(self, automation_id: int, origin: Origin = "agendada") -> object:
        self.runs.append((automation_id, origin))
        return None


def _montar(
    tmp_path: Path, agora: datetime
) -> tuple[AutomationScheduler, _Relogio, _Corredor, object]:
    db = Database(tmp_path / "jarbas.sqlite3")
    conn = db.connect()
    db.upgrade(conn)
    relogio = _Relogio(agora)
    corredor = _Corredor()
    scheduler = AutomationScheduler(conn, corredor, clock=relogio)
    return scheduler, relogio, corredor, conn


def _criar_aprovada(scheduler: AutomationScheduler, schedule: Schedule, nome: str = "A") -> int:
    auto = scheduler._repo.create(nome, STEPS, schedule)
    return scheduler.approve(auto.id).id


def test_proxima_ocorrencia_e_a_primeira_depois_de_agora() -> None:
    agenda = DailySchedule(("09:00", "18:00"))

    assert next_occurrence(agenda, _at(10, 8, 0)) == _at(10, 9, 0)
    assert next_occurrence(agenda, _at(10, 9, 0)) == _at(10, 18, 0)  # estritamente depois
    assert next_occurrence(agenda, _at(10, 18, 0)) == _at(11, 9, 0)


def test_agenda_semanal_e_mensal_pulam_os_dias_certos() -> None:
    # 2026-12-10 é quinta-feira (isoweekday 4).
    semanal = WeeklySchedule((1,), ("08:00",))  # segunda
    mensal = MonthlySchedule(1, ("07:00",))

    assert next_occurrence(semanal, _at(10, 9, 0)) == _at(14, 8, 0)
    assert next_occurrence(mensal, _at(10, 9, 0)) == datetime(2027, 1, 1, 7, 0, tzinfo=TZ)


def test_intervalo_conta_a_partir_do_momento_dado() -> None:
    assert next_occurrence(IntervalSchedule(120), _at(10, 10, 0)) == _at(10, 12, 0)


def test_dispara_no_horario_e_avanca_para_o_proximo(tmp_path: Path) -> None:
    scheduler, relogio, corredor, _ = _montar(tmp_path, _at(10, 8, 0))
    auto_id = _criar_aprovada(scheduler, DailySchedule(("09:00", "18:00")))

    relogio.agora = _at(10, 8, 59)
    assert asyncio.run(scheduler.tick()) == 0

    relogio.agora = _at(10, 9, 0, 20)
    assert asyncio.run(scheduler.tick()) == 1
    assert corredor.runs == [(auto_id, "agendada")]
    assert scheduler._repo.get(auto_id).next_run_at == _at(10, 18, 0).isoformat(  # type: ignore[union-attr]
        timespec="seconds"
    )


def test_mesmo_horario_nao_dispara_duas_vezes(tmp_path: Path) -> None:
    scheduler, relogio, corredor, _ = _montar(tmp_path, _at(10, 8, 0))
    _criar_aprovada(scheduler, DailySchedule(("09:00",)))

    relogio.agora = _at(10, 9, 0, 5)
    asyncio.run(scheduler.tick())
    asyncio.run(scheduler.tick())

    assert len(corredor.runs) == 1


def test_recupera_execucoes_perdidas_em_ordem_e_marca_como_perdidas(tmp_path: Path) -> None:
    # Aprovada às 8h do dia 10; o Jarbas ficou fechado até o dia 11 às 10h.
    scheduler, relogio, corredor, _ = _montar(tmp_path, _at(10, 8, 0))
    auto_id = _criar_aprovada(scheduler, DailySchedule(("09:00", "18:00")))

    relogio.agora = _at(11, 10, 0)
    total = asyncio.run(scheduler.tick())

    assert total == 3  # dia 10 às 9h, dia 10 às 18h e dia 11 às 9h
    assert corredor.runs == [(auto_id, "perdida")] * 3
    assert scheduler._repo.get(auto_id).next_run_at == _at(11, 18, 0).isoformat(  # type: ignore[union-attr]
        timespec="seconds"
    )


def test_ocorrencia_recente_nao_e_marcada_como_perdida(tmp_path: Path) -> None:
    scheduler, relogio, corredor, _ = _montar(tmp_path, _at(10, 8, 0))
    _criar_aprovada(scheduler, DailySchedule(("09:00",)))

    relogio.agora = _at(10, 9, 1)  # 1 minuto depois: dentro da janela de um tick
    asyncio.run(scheduler.tick())

    assert [origin for _, origin in corredor.runs] == ["agendada"]


def test_pausada_nao_acumula_e_religar_recalcula(tmp_path: Path) -> None:
    scheduler, relogio, corredor, _ = _montar(tmp_path, _at(10, 8, 0))
    auto_id = _criar_aprovada(scheduler, DailySchedule(("09:00", "18:00")))

    relogio.agora = _at(10, 8, 30)
    scheduler.set_active(auto_id, False)

    relogio.agora = _at(11, 10, 0)
    assert asyncio.run(scheduler.tick()) == 0
    assert corredor.runs == []

    scheduler.set_active(auto_id, True)
    assert scheduler._repo.get(auto_id).next_run_at == _at(11, 18, 0).isoformat(  # type: ignore[union-attr]
        timespec="seconds"
    )

    relogio.agora = _at(11, 18, 0, 10)
    asyncio.run(scheduler.tick())
    assert corredor.runs == [(auto_id, "agendada")]


def test_pendente_de_aprovacao_nao_e_agendada(tmp_path: Path) -> None:
    scheduler, relogio, corredor, _ = _montar(tmp_path, _at(10, 8, 0))
    scheduler._repo.create("A", STEPS, DailySchedule(("09:00",)))

    relogio.agora = _at(10, 9, 30)
    assert asyncio.run(scheduler.tick()) == 0
    assert corredor.runs == []


def test_intervalo_dispara_no_ritmo_sem_derivar(tmp_path: Path) -> None:
    scheduler, relogio, corredor, _ = _montar(tmp_path, _at(10, 10, 0))
    auto_id = _criar_aprovada(scheduler, IntervalSchedule(30))

    relogio.agora = _at(10, 10, 31)
    asyncio.run(scheduler.tick())

    assert corredor.runs == [(auto_id, "agendada")]
    assert scheduler._repo.get(auto_id).next_run_at == _at(10, 11, 0).isoformat(  # type: ignore[union-attr]
        timespec="seconds"
    )


def test_occurrences_between_lista_todas_as_do_intervalo_faltante() -> None:
    encontradas = occurrences_between(DailySchedule(("09:00",)), _at(10, 8, 0), _at(12, 10, 0))

    assert encontradas == [_at(10, 9, 0), _at(11, 9, 0), _at(12, 9, 0)]


def test_start_liga_o_disparo_periodico_e_stop_desliga(tmp_path: Path) -> None:
    scheduler, _, _, _ = _montar(tmp_path, _at(10, 8, 0))

    async def ciclo() -> tuple[bool, bool]:
        scheduler.start()
        ligado = scheduler.is_running
        scheduler.stop()
        return ligado, scheduler.is_running

    assert asyncio.run(ciclo()) == (True, False)


def test_horario_que_nao_existe_no_horario_de_verao_vira_a_primeira_hora_valida() -> None:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    try:
        ny = ZoneInfo("America/New_York")
    except ZoneInfoNotFoundError:  # pragma: no cover - sem banco de fusos no sistema
        import pytest

        pytest.skip("banco de fusos horários indisponível")
    # Em 08/03/2026 os relógios de Nova York pulam de 2h para 3h: 2h30 não existe.
    antes = datetime(2026, 3, 8, 0, 0, tzinfo=ny)

    proxima = next_occurrence(DailySchedule(("02:30",)), antes)

    assert proxima.astimezone(ny).hour == 3
    assert proxima.astimezone(ny).date().day == 8
    # No dia seguinte volta ao horário normal.
    seguinte = next_occurrence(DailySchedule(("02:30",)), proxima)
    assert (seguinte.astimezone(ny).hour, seguinte.astimezone(ny).minute) == (2, 30)
    assert seguinte.astimezone(ny).date().day == 9


class _CorredorQueInterrompe(_Corredor):
    """Executor falso que, na enésima execução, roda `acao` (fechar o app, pausar...)."""

    def __init__(self, na_execucao: int, acao: object) -> None:
        super().__init__()
        self._na_execucao = na_execucao
        self._acao = acao

    async def run(self, automation_id: int, origin: Origin = "agendada") -> object:
        self.runs.append((automation_id, origin))
        if len(self.runs) == self._na_execucao:
            self._acao()  # type: ignore[operator]
        return None


class _AppFechou(Exception):
    pass


def _fechar() -> None:
    raise _AppFechou


def test_fila_de_perdidas_grava_o_progresso_e_nao_repete_ao_reabrir(tmp_path: Path) -> None:
    scheduler, relogio, _, _ = _montar(tmp_path, _at(10, 8, 0))
    _criar_aprovada(scheduler, DailySchedule(("09:00", "18:00")))
    relogio.agora = _at(11, 19, 0)  # 4 perdidas: 10 às 9h e 18h, 11 às 9h e 18h

    # O app fecha durante a 2ª execução da fila.
    fecha = _CorredorQueInterrompe(2, _fechar)
    scheduler._runner = fecha
    with contextlib.suppress(_AppFechou):
        asyncio.run(scheduler.tick())

    # Ao reabrir, só a 2ª (que não terminou) e as seguintes rodam.
    reaberto = _Corredor()
    scheduler._runner = reaberto
    assert asyncio.run(scheduler.tick()) == 3
    assert len(fecha.runs) + len(reaberto.runs) == 5  # a 2ª é a única tentada de novo


def test_pausar_no_meio_da_fila_para_as_perdidas_restantes(tmp_path: Path) -> None:
    scheduler, relogio, _, _ = _montar(tmp_path, _at(10, 8, 0))
    auto_id = _criar_aprovada(scheduler, DailySchedule(("09:00", "18:00")))
    relogio.agora = _at(11, 19, 0)

    corredor = _CorredorQueInterrompe(1, lambda: scheduler.set_active(auto_id, False))
    scheduler._runner = corredor

    assert asyncio.run(scheduler.tick()) == 1
    assert corredor.runs == [(auto_id, "perdida")]
    assert scheduler._repo.get(auto_id).next_run_at is None  # type: ignore[union-attr]


def test_apagar_no_meio_da_fila_nao_derruba_o_tick(tmp_path: Path) -> None:
    scheduler, relogio, _, _ = _montar(tmp_path, _at(10, 8, 0))
    auto_id = _criar_aprovada(scheduler, DailySchedule(("09:00", "18:00")))
    relogio.agora = _at(11, 19, 0)

    corredor = _CorredorQueInterrompe(1, lambda: scheduler.delete(auto_id))
    scheduler._runner = corredor

    assert asyncio.run(scheduler.tick()) == 1
