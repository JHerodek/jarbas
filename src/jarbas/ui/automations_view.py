"""Controlador da tela de automações: listar, criar, aprovar, pausar, rodar agora e ver o log.

A lógica está no `AutomationScheduler` e no `AutomationRunner`; aqui só traduzimos o que
o usuário digita para uma agenda e mostramos o resultado em pt-BR. Rodar agora cria uma
execução manual na fila da automação, fora da thread da interface.
"""

import asyncio
import json
from collections.abc import Callable, Coroutine
from datetime import datetime
from typing import Any

from PySide6.QtCore import Property, QObject, Signal, Slot

from jarbas.automations.model import (
    MAX_TIMES_PER_DAY,
    Automation,
    AutomationError,
    AutomationRepository,
    DailySchedule,
    EngineStep,
    IntervalSchedule,
    MonthlySchedule,
    Schedule,
    WeeklySchedule,
)
from jarbas.automations.runner import AutomationRunner, RunRecord
from jarbas.automations.scheduler import AutomationScheduler

KIND_LABELS = {
    "diaria": "Diária",
    "semanal": "Semanal",
    "mensal": "Mensal",
    "intervalo": "Intervalo",
}
WEEKDAY_NAMES = {"seg": 1, "ter": 2, "qua": 3, "qui": 4, "sex": 5, "sab": 6, "dom": 7}
STATUS_LABELS = {
    "ativa": "Ativa",
    "pausada": "Pausada",
    "aguardando": "Aguardando aprovação",
}
RUN_STATUS_LABELS = {
    "ok": "deu certo",
    "falhou": "falhou",
    "aguardando aprovação": "aguardando aprovação",
    None: "em andamento",
}
ORIGIN_LABELS = {"agendada": "no horário", "perdida": "perdida", "manual": "manual"}

Spawn = Callable[[Coroutine[Any, Any, object]], object]


def parse_schedule(kind: str, times: str = "", days: str = "", interval: str = "") -> Schedule:
    """Monta a agenda a partir do que foi digitado na tela. Erros saem em pt-BR."""
    if kind == "intervalo":
        try:
            minutes = int(interval)
        except ValueError as exc:
            raise AutomationError("informe o intervalo em minutos, como 120") from exc
        return IntervalSchedule(minutes)

    hours = _parse_times(times)
    if kind == "diaria":
        return DailySchedule(hours)
    if kind == "semanal":
        return WeeklySchedule(_parse_weekdays(days), hours)
    if kind == "mensal":
        try:
            day = int(days)
        except ValueError as exc:
            raise AutomationError("informe o dia do mês, de 1 a 28") from exc
        return MonthlySchedule(day, hours)
    raise AutomationError(f"tipo de agenda desconhecido: {kind!r}")


def _parse_times(text: str) -> tuple[str, ...]:
    parts = tuple(part.strip() for part in text.split(",") if part.strip())
    if not 1 <= len(parts) <= MAX_TIMES_PER_DAY:
        raise AutomationError("informe de 1 a 3 horários, como 09:00, 18:00")
    return parts


def _parse_weekdays(text: str) -> tuple[int, ...]:
    days: list[int] = []
    for part in text.split(","):
        key = part.strip().lower()[:3]
        if not key:
            continue
        if key not in WEEKDAY_NAMES:
            raise AutomationError(f"dia da semana não reconhecido: {part.strip()!r}")
        days.append(WEEKDAY_NAMES[key])
    if not days:
        raise AutomationError("escolha pelo menos um dia da semana, como seg, qua")
    return tuple(days)


def schedule_label(schedule: Schedule) -> str:
    match schedule:
        case DailySchedule(times=times):
            return f"Todo dia às {' e '.join(times)}"
        case WeeklySchedule(weekdays=weekdays, times=times):
            names = ", ".join(n for n, d in WEEKDAY_NAMES.items() if d in weekdays)
            return f"Toda semana ({names}) às {' e '.join(times)}"
        case MonthlySchedule(day=day, times=times):
            return f"Dia {day} de cada mês às {' e '.join(times)}"
        case IntervalSchedule(every_minutes=minutes):
            return f"A cada {minutes} minutos"


def _when(iso: str | None) -> str:
    if iso is None:
        return "—"
    # O log guarda UTC; a tela mostra o horário do Windows.
    return datetime.fromisoformat(iso).astimezone().strftime("%d/%m %H:%M")


def _status_of(auto: Automation) -> str:
    if not auto.approved:
        return "aguardando"
    return "ativa" if auto.active else "pausada"


class AutomationsController(QObject):
    changed = Signal()
    messageChanged = Signal()

    def __init__(
        self,
        repo: AutomationRepository,
        scheduler: AutomationScheduler,
        runner: AutomationRunner,
        *,
        spawn: Spawn = asyncio.ensure_future,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._repo = repo
        self._scheduler = scheduler
        self._runner = runner
        self._spawn = spawn
        self._message = ""
        self.last_task: object | None = None

    @Property(str, notify=messageChanged)
    def message(self) -> str:
        return self._message

    @Property(str, notify=changed)
    def automationsJson(self) -> str:  # noqa: N802 - nome usado pela tela
        """A lista de automações como JSON, para a tela."""
        return json.dumps(self.automations(), ensure_ascii=False)

    # Os slots levam o nome que a tela chama: o PySide procura o método com o mesmo nome.
    @Slot(int, result=str)
    def logJson(self, automation_id: int) -> str:  # noqa: N802
        return json.dumps(self.log(automation_id), ensure_ascii=False)

    log_json = logJson

    def refresh(self) -> None:
        """Pede à tela que releia a lista e o log (ex.: o agendador rodou algo)."""
        self._touch()

    def _say(self, text: str) -> None:
        self._message = text
        self.messageChanged.emit()

    def _touch(self) -> None:
        self.changed.emit()

    # --- ações -------------------------------------------------------------

    def automations(self) -> list[dict[str, Any]]:
        """Linhas da lista, na ordem de criação."""
        return [
            {
                "id": auto.id,
                "name": auto.name,
                "schedule": schedule_label(auto.schedule),
                "status": STATUS_LABELS[_status_of(auto)],
                "active": auto.active,
                "approved": auto.approved,
                "next_run": _when(auto.next_run_at) if auto.approved and auto.active else "—",
            }
            for auto in self._repo.list()
        ]

    @Slot(str, str, str, str, str, str, result=int)
    def create(
        self,
        name: str,
        prompt: str,
        kind: str,
        times: str = "",
        days: str = "",
        interval: str = "",
    ) -> int:
        """Cria uma automação de passo de motor, sem aprovação até o usuário aprovar.

        `kind` é `diaria`, `semanal`, `mensal` ou `intervalo`; `times` traz os horários
        separados por vírgula, `days` os dias (semanal) ou o dia (mensal), e `interval`
        os minutos do intervalo. Devolve o id, ou 0 se a agenda foi recusada.
        """
        try:
            schedule = parse_schedule(kind, times, days, interval)
            auto = self._repo.create(name, (EngineStep(prompt),), schedule)
        except AutomationError as exc:
            self._say(str(exc))
            return 0
        self._say(f"Automação '{auto.name}' criada. Confira os passos e aprove para ela rodar.")
        self._touch()
        return auto.id

    @Slot(int)
    def approve(self, automation_id: int) -> None:
        self._guard(lambda: self._scheduler.approve(automation_id), "Automação aprovada.")

    @Slot(int)
    def toggleActive(self, automation_id: int) -> None:  # noqa: N802
        auto = self._repo.get(automation_id)
        if auto is None:
            self._say("Essa automação não existe mais.")
            return
        now_active = not auto.active
        self._guard(
            lambda: self._scheduler.set_active(automation_id, now_active),
            "Automação religada." if now_active else "Automação pausada.",
        )

    @Slot(int)
    def runNow(self, automation_id: int) -> None:  # noqa: N802
        """Pede uma execução manual. O resultado aparece no log quando terminar."""
        if self._repo.get(automation_id) is None:
            self._say("Essa automação não existe mais.")
            return
        self.last_task = self._spawn(self._runner.run(automation_id, "manual"))
        if isinstance(self.last_task, asyncio.Future):
            self.last_task.add_done_callback(lambda _done: self._touch())
        self._say("Execução manual pedida. O resultado aparece no log.")

    toggle_active = toggleActive
    run_now = runNow

    def log(self, automation_id: int) -> list[dict[str, Any]]:
        """Log da automação, da execução mais recente para a mais antiga."""
        return [_run_row(record) for record in self._runner.list_runs(automation_id)]

    def _guard(self, action: Callable[[], object], ok: str) -> None:
        try:
            action()
        except AutomationError as exc:
            self._say(str(exc))
            return
        self._say(ok)
        self._touch()


def _run_row(record: RunRecord) -> dict[str, Any]:
    status = RUN_STATUS_LABELS[record.status]
    origin = ORIGIN_LABELS[record.origin]
    detail = f" (passo {record.failed_step})" if record.failed_step else ""
    return {
        "started": _when(record.started_at),
        "status": status + detail,
        "origin": origin,
        "summary": record.summary,
    }
