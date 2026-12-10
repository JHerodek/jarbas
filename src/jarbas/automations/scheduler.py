"""Agendador interno: dispara as automações enquanto o Jarbas está aberto.

- `occurrences_between` e `next_occurrence` calculam os horários a partir da agenda.
  Não dependem de relógio: recebem o instante e devolvem datas.
- `AutomationScheduler.tick` compara a agenda com o relógio e roda cada ocorrência
  vencida pelo executor. Uma ocorrência que passou antes da janela do último tick
  (ou seja, com o Jarbas fechado) é marcada `perdida`; todas as perdidas rodam em
  sequência, na ordem do horário, antes das ocorrências novas.
- APScheduler chama `tick` a cada poucos segundos (`start`/`stop`).
- Automação pausada não acumula ocorrências: ao religar, a próxima é a primeira depois.
"""

import asyncio
import sqlite3
from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta, tzinfo
from typing import Protocol

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger
from tzlocal import get_localzone

from jarbas.automations.model import (
    Automation,
    AutomationError,
    AutomationRepository,
    DailySchedule,
    IntervalSchedule,
    MonthlySchedule,
    Schedule,
    Step,
    WeeklySchedule,
)
from jarbas.automations.runner import Origin

TICK_SECONDS = 30
# Ocorrência mais antiga que isto antes do instante do tick não foi vista por um app aberto.
LATE_AFTER = timedelta(minutes=2)
JOB_ID = "automations-tick"

_SEARCH_DAYS = 400  # cobre o mês mais longo e agendas semanais ou mensais


class RunsAutomations(Protocol):
    """Quem executa a automação; o `AutomationRunner` real cumpre este contrato."""

    async def run(self, automation_id: int, origin: Origin = "agendada") -> object: ...


def _at(day: date, hhmm: str, tz: tzinfo | None) -> datetime:
    hour, minute = (int(part) for part in hhmm.split(":"))
    moment = datetime.combine(day, time(hour, minute), tzinfo=tz)
    # Horário que não existe (salto do horário de verão) vira a primeira hora válida seguinte:
    # ir ao instante absoluto e voltar ao fuso normaliza o relógio de parede.
    return moment.astimezone(UTC).astimezone(tz) if tz is not None else moment


def _day_matches(schedule: Schedule, day: date) -> bool:
    match schedule:
        case DailySchedule():
            return True
        case WeeklySchedule(weekdays=weekdays):
            return day.isoweekday() in weekdays
        case MonthlySchedule(day=monthday):
            return day.day == monthday
        case IntervalSchedule():
            return False  # intervalo não usa dias: tratado à parte


def _times_of(schedule: Schedule) -> tuple[str, ...]:
    match schedule:
        case (
            DailySchedule(times=times) | WeeklySchedule(times=times) | MonthlySchedule(times=times)
        ):
            return tuple(sorted(times))
        case IntervalSchedule():
            return ()


def occurrences_between(schedule: Schedule, start: datetime, end: datetime) -> list[datetime]:
    """Ocorrências de `start` até `end`, inclusive, em ordem. `start` precisa ser aware."""
    if isinstance(schedule, IntervalSchedule):
        step = timedelta(minutes=schedule.every_minutes)
        found: list[datetime] = []
        current = start
        while current <= end:
            found.append(current)
            current += step
        return found

    found = []
    day = start.date()
    while day <= end.date():
        if _day_matches(schedule, day):
            for hhmm in _times_of(schedule):
                moment = _at(day, hhmm, start.tzinfo)
                if start.timestamp() <= moment.timestamp() <= end.timestamp():
                    found.append(moment)
        day += timedelta(days=1)
    return found


def next_occurrence(schedule: Schedule, after: datetime) -> datetime:
    """Primeira ocorrência estritamente depois de `after`. Intervalo: `after` + N minutos."""
    if isinstance(schedule, IntervalSchedule):
        return after + timedelta(minutes=schedule.every_minutes)
    day = after.date()
    for _ in range(_SEARCH_DAYS):
        if _day_matches(schedule, day):
            for hhmm in _times_of(schedule):
                moment = _at(day, hhmm, after.tzinfo)
                if moment.timestamp() > after.timestamp():
                    return moment
        day += timedelta(days=1)
    raise AutomationError("a agenda não tem próxima ocorrência")


def _next_after_due(schedule: Schedule, last_due: datetime, now: datetime) -> datetime:
    """Próxima ocorrência depois de `now`, sem perder o ritmo do intervalo."""
    if isinstance(schedule, IntervalSchedule):
        step = timedelta(minutes=schedule.every_minutes)
        following = last_due + step
        while following <= now:
            following += step
        return following
    return next_occurrence(schedule, now)


def _local_now() -> datetime:
    """Agora, no fuso do Windows: os horários da agenda são locais."""
    return datetime.now(get_localzone())


class AutomationScheduler:
    def __init__(
        self,
        conn: sqlite3.Connection,
        runner: RunsAutomations,
        *,
        clock: Callable[[], datetime] = _local_now,
        on_runs: Callable[[int], None] | None = None,
        tick_seconds: int = TICK_SECONDS,
    ) -> None:
        self._repo = AutomationRepository(conn)
        self._runner = runner
        self._clock = clock
        self._on_runs = on_runs
        self._tick_seconds = tick_seconds
        self._busy = False
        self._apscheduler: AsyncIOScheduler | None = None

    # --- ações do usuário: mantêm o próximo horário em dia -------------------

    def approve(self, automation_id: int) -> Automation:
        return self._arm(self._repo.approve(automation_id), force=True)

    def update(
        self,
        automation_id: int,
        name: str,
        steps: tuple[Step, ...],
        schedule: Schedule,
        secret_env: tuple[str, ...] = (),
    ) -> Automation:
        before = self._repo.get(automation_id)
        changed_schedule = before is None or before.schedule != schedule
        auto = self._repo.update(automation_id, name, steps, schedule, secret_env)
        return self._arm(auto, force=changed_schedule)

    def set_active(self, automation_id: int, active: bool) -> Automation:
        return self._arm(self._repo.set_active(automation_id, active), force=True)

    def delete(self, automation_id: int) -> None:
        self._repo.delete(automation_id)

    def _arm(self, auto: Automation, *, force: bool) -> Automation:
        """Define o próximo horário: nenhum se pausada ou sem aprovação."""
        if not (auto.active and auto.approved):
            self._repo.set_next_run(auto.id, None)
        elif force or auto.next_run_at is None:
            nxt = next_occurrence(auto.schedule, self._clock())
            self._repo.set_next_run(auto.id, nxt.isoformat(timespec="seconds"))
        refreshed = self._repo.get(auto.id)
        if refreshed is None:
            raise AutomationError(f"automação {auto.id} não existe")
        return refreshed

    # --- disparo -----------------------------------------------------------

    async def tick(self) -> int:
        """Roda as ocorrências vencidas. Devolve quantas execuções foram disparadas."""
        if self._busy:
            return 0  # um tick anterior ainda roda; as ocorrências ficam para o próximo
        self._busy = True
        try:
            now = self._clock()
            due_autos = [a for a in self._repo.list() if a.active and a.approved]
            counts = await asyncio.gather(*(self._run_due(a, now) for a in due_autos))
            total = sum(counts)
            if total and self._on_runs is not None:
                self._on_runs(total)
            return total
        finally:
            self._busy = False

    async def _run_due(self, auto: Automation, now: datetime) -> int:
        if auto.next_run_at is None:
            self._arm(auto, force=True)
            return 0
        # O ISO guardado traz só o deslocamento; o fuso real (com horário de verão) vem do relógio.
        start = datetime.fromisoformat(auto.next_run_at).astimezone(now.tzinfo)
        due = occurrences_between(auto.schedule, start, now)
        if not due:
            return 0
        ran = 0
        for index, occurrence in enumerate(due):
            # Pausada, apagada ou com agenda nova no meio da fila: as que faltam não rodam
            # (pausar e editar já rearmaram o próximo horário).
            if not self._still_armed(auto):
                return ran
            origin: Origin = "perdida" if occurrence < now - LATE_AFTER else "agendada"
            await self._runner.run(auto.id, origin)
            ran += 1
            if not self._still_armed(auto):
                return ran
            # Grava o progresso a cada execução: se o app fechar no meio da fila, as que já
            # rodaram não rodam de novo na próxima abertura.
            if index + 1 < len(due):
                following = due[index + 1]
            else:
                following = _next_after_due(auto.schedule, occurrence, now)
            self._repo.set_next_run(auto.id, following.isoformat(timespec="seconds"))
        return ran

    def _still_armed(self, auto: Automation) -> bool:
        """A automação ainda existe, está ligada e aprovada, e com a mesma agenda."""
        current = self._repo.get(auto.id)
        return (
            current is not None
            and current.active
            and current.approved
            and current.schedule == auto.schedule
        )

    # --- APScheduler -------------------------------------------------------

    @property
    def is_running(self) -> bool:
        return self._apscheduler is not None

    def start(self) -> None:
        """Liga o disparo periódico. Precisa de um loop asyncio rodando."""
        if self._apscheduler is not None:
            return
        scheduler = AsyncIOScheduler()
        scheduler.add_job(
            self.tick,
            IntervalTrigger(seconds=self._tick_seconds),
            id=JOB_ID,
            max_instances=1,
            coalesce=True,
        )
        # Primeiro tick logo ao iniciar: recupera as execuções perdidas.
        scheduler.add_job(self.tick, DateTrigger(run_date=self._clock()), id=f"{JOB_ID}-start")
        scheduler.start()
        self._apscheduler = scheduler

    def stop(self) -> None:
        if self._apscheduler is not None:
            self._apscheduler.shutdown(wait=False)
            self._apscheduler = None
