"""Modelo e armazenamento das automações agendadas (tabela `automations`).

Regras fixas, da spec em `specs/features/automations/spec.md`:
- agendas de horário fixo aceitam de 1 a 3 horários por dia;
- a agenda mensal aceita do dia 1 ao 28;
- o intervalo mínimo é de 15 minutos;
- mudar passos, agenda ou segredos tira a automação da versão aprovada.
"""

import json
import re
import sqlite3
from dataclasses import dataclass
from typing import Any

MAX_TIMES_PER_DAY = 3
MIN_INTERVAL_MINUTES = 15
TOOL_STEPS = frozenset({"get_time", "list_dir", "read_file", "write_file"})

_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_SECRET_NAME = re.compile(r"^[A-Z][A-Z0-9_]*$")


class AutomationError(ValueError):
    """Dado de automação inválido ou automação inexistente."""


# --- Passos ---------------------------------------------------------------


@dataclass(frozen=True)
class ScriptStep:
    script: str
    args: tuple[str, ...] = ()


@dataclass(frozen=True)
class EngineStep:
    prompt: str


@dataclass(frozen=True)
class ToolStep:
    tool: str
    args: dict[str, str]


Step = ScriptStep | EngineStep | ToolStep


# --- Agenda ---------------------------------------------------------------


def _check_times(times: tuple[str, ...]) -> None:
    if not 1 <= len(times) <= MAX_TIMES_PER_DAY:
        raise AutomationError("informe de 1 a 3 horários por dia")
    for time_of_day in times:
        if not _TIME.match(time_of_day):
            raise AutomationError(f"horário inválido: {time_of_day!r} (use HH:MM)")
    if len(set(times)) != len(times):
        raise AutomationError("horários repetidos no mesmo dia")


@dataclass(frozen=True)
class DailySchedule:
    times: tuple[str, ...]

    def __post_init__(self) -> None:
        _check_times(self.times)


@dataclass(frozen=True)
class WeeklySchedule:
    weekdays: tuple[int, ...]  # 1 = segunda ... 7 = domingo
    times: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.weekdays or any(not 1 <= day <= 7 for day in self.weekdays):
            raise AutomationError("dias da semana devem ser de 1 (segunda) a 7 (domingo)")
        if len(set(self.weekdays)) != len(self.weekdays):
            raise AutomationError("dias da semana repetidos")
        _check_times(self.times)


@dataclass(frozen=True)
class MonthlySchedule:
    day: int
    times: tuple[str, ...]

    def __post_init__(self) -> None:
        if not 1 <= self.day <= 28:
            raise AutomationError("dia do mês deve ser de 1 a 28")
        _check_times(self.times)


@dataclass(frozen=True)
class IntervalSchedule:
    every_minutes: int

    def __post_init__(self) -> None:
        if self.every_minutes < MIN_INTERVAL_MINUTES:
            raise AutomationError(f"intervalo mínimo é de {MIN_INTERVAL_MINUTES} minutos")


Schedule = DailySchedule | WeeklySchedule | MonthlySchedule | IntervalSchedule


# --- Automação ------------------------------------------------------------


@dataclass(frozen=True)
class Automation:
    id: int
    name: str
    steps: tuple[Step, ...]
    schedule: Schedule
    secret_env: tuple[str, ...]
    active: bool
    approved: bool  # True só se a definição atual é a que o usuário aprovou
    next_run_at: str | None


def _check_definition(name: str, steps: tuple[Step, ...], secret_env: tuple[str, ...]) -> None:
    if not name.strip():
        raise AutomationError("a automação precisa de um nome")
    if not steps:
        raise AutomationError("a automação precisa de pelo menos um passo")
    for step in steps:
        match step:
            case ScriptStep(script=script):
                if not script.strip():
                    raise AutomationError("passo de script sem nome")
            case EngineStep(prompt=prompt):
                if not prompt.strip():
                    raise AutomationError("passo de motor sem instrução")
            case ToolStep(tool=tool):
                if tool not in TOOL_STEPS:
                    raise AutomationError(f"ferramenta não permitida em passo: {tool!r}")
    for secret in secret_env:
        if not _SECRET_NAME.match(secret):
            raise AutomationError(
                f"nome de variável de ambiente inválido: {secret!r} (use MAIÚSCULAS, números e _)"
            )


# --- Serialização ---------------------------------------------------------


def _step_to_dict(step: Step) -> dict[str, Any]:
    match step:
        case ScriptStep(script=script, args=args):
            return {"kind": "script", "script": script, "args": list(args)}
        case EngineStep(prompt=prompt):
            return {"kind": "engine", "prompt": prompt}
        case ToolStep(tool=tool, args=args):
            return {"kind": "tool", "tool": tool, "args": dict(args)}


def _step_from_dict(data: dict[str, Any]) -> Step:
    kind = data.get("kind")
    if kind == "script":
        return ScriptStep(str(data["script"]), tuple(str(a) for a in data["args"]))
    if kind == "engine":
        return EngineStep(str(data["prompt"]))
    if kind == "tool":
        return ToolStep(str(data["tool"]), {str(k): str(v) for k, v in data["args"].items()})
    raise AutomationError(f"tipo de passo desconhecido: {kind!r}")


def _schedule_to_dict(schedule: Schedule) -> dict[str, Any]:
    match schedule:
        case DailySchedule(times=times):
            return {"kind": "daily", "times": list(times)}
        case WeeklySchedule(weekdays=weekdays, times=times):
            return {"kind": "weekly", "weekdays": list(weekdays), "times": list(times)}
        case MonthlySchedule(day=day, times=times):
            return {"kind": "monthly", "day": day, "times": list(times)}
        case IntervalSchedule(every_minutes=minutes):
            return {"kind": "interval", "every_minutes": minutes}


def _schedule_from_dict(data: dict[str, Any]) -> Schedule:
    kind = data.get("kind")
    if kind == "daily":
        return DailySchedule(tuple(str(t) for t in data["times"]))
    if kind == "weekly":
        return WeeklySchedule(
            tuple(int(d) for d in data["weekdays"]), tuple(str(t) for t in data["times"])
        )
    if kind == "monthly":
        return MonthlySchedule(int(data["day"]), tuple(str(t) for t in data["times"]))
    if kind == "interval":
        return IntervalSchedule(int(data["every_minutes"]))
    raise AutomationError(f"tipo de agenda desconhecido: {kind!r}")


def _definition_json(
    steps: tuple[Step, ...], schedule: Schedule, secret_env: tuple[str, ...]
) -> str:
    """Forma canônica da definição: a que é comparada com a versão aprovada."""
    return json.dumps(
        {
            "steps": [_step_to_dict(s) for s in steps],
            "schedule": _schedule_to_dict(schedule),
            "secret_env": list(secret_env),
        },
        sort_keys=True,
        ensure_ascii=False,
    )


# --- Repositório ----------------------------------------------------------

_COLUMNS = "id, name, steps, schedule, secret_env, approved_definition, active, next_run_at"


class AutomationRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def create(
        self,
        name: str,
        steps: tuple[Step, ...],
        schedule: Schedule,
        secret_env: tuple[str, ...] = (),
    ) -> Automation:
        """Cria a automação ativa, mas ainda sem aprovação: não roda até `approve`."""
        _check_definition(name, steps, secret_env)
        cursor = self._conn.execute(
            "INSERT INTO automations (name, steps, schedule, secret_env) VALUES (?, ?, ?, ?)",
            (name.strip(), *self._encode(steps, schedule, secret_env)),
        )
        return self._require(int(cursor.lastrowid or 0))

    def get(self, automation_id: int) -> Automation | None:
        row = self._conn.execute(
            f"SELECT {_COLUMNS} FROM automations WHERE id = ?", (automation_id,)
        ).fetchone()
        return None if row is None else _from_row(row)

    def list(self) -> list[Automation]:
        rows = self._conn.execute(f"SELECT {_COLUMNS} FROM automations ORDER BY id").fetchall()
        return [_from_row(row) for row in rows]

    def update(
        self,
        automation_id: int,
        name: str,
        steps: tuple[Step, ...],
        schedule: Schedule,
        secret_env: tuple[str, ...] = (),
    ) -> Automation:
        """Troca a definição. Se passos, agenda ou segredos mudarem, a aprovação some."""
        _check_definition(name, steps, secret_env)
        self._require(automation_id)
        self._conn.execute(
            "UPDATE automations SET name = ?, steps = ?, schedule = ?, secret_env = ?, "
            "updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (name.strip(), *self._encode(steps, schedule, secret_env), automation_id),
        )
        return self._require(automation_id)

    def approve(self, automation_id: int) -> Automation:
        """Grava a definição atual como a versão aprovada pelo usuário."""
        auto = self._require(automation_id)
        definition = _definition_json(auto.steps, auto.schedule, auto.secret_env)
        self._conn.execute(
            "UPDATE automations SET approved_definition = ?, updated_at = CURRENT_TIMESTAMP "
            "WHERE id = ?",
            (definition, automation_id),
        )
        return self._require(automation_id)

    def set_active(self, automation_id: int, active: bool) -> Automation:
        self._require(automation_id)
        self._conn.execute(
            "UPDATE automations SET active = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (1 if active else 0, automation_id),
        )
        return self._require(automation_id)

    def set_next_run(self, automation_id: int, next_run_at: str | None) -> None:
        self._conn.execute(
            "UPDATE automations SET next_run_at = ? WHERE id = ?", (next_run_at, automation_id)
        )

    def delete(self, automation_id: int) -> None:
        """Apaga a automação e, por cascata, o log dela."""
        self._require(automation_id)
        self._conn.execute("DELETE FROM automations WHERE id = ?", (automation_id,))

    def _require(self, automation_id: int) -> Automation:
        auto = self.get(automation_id)
        if auto is None:
            raise AutomationError(f"automação {automation_id} não existe")
        return auto

    @staticmethod
    def _encode(
        steps: tuple[Step, ...], schedule: Schedule, secret_env: tuple[str, ...]
    ) -> tuple[str, str, str]:
        return (
            json.dumps([_step_to_dict(s) for s in steps], ensure_ascii=False),
            json.dumps(_schedule_to_dict(schedule), ensure_ascii=False),
            json.dumps(list(secret_env), ensure_ascii=False),
        )


def _from_row(row: tuple[Any, ...]) -> Automation:
    # sqlite3 devolve valores sem tipo fixo; cada coluna é convertida aqui.
    automation_id, name, steps_json, schedule_json, secret_json, approved_def, active, next_run = (
        row
    )
    steps = tuple(_step_from_dict(d) for d in json.loads(str(steps_json)))
    schedule = _schedule_from_dict(json.loads(str(schedule_json)))
    secret_env = tuple(str(s) for s in json.loads(str(secret_json)))
    current = _definition_json(steps, schedule, secret_env)
    return Automation(
        id=int(automation_id),
        name=str(name),
        steps=steps,
        schedule=schedule,
        secret_env=secret_env,
        active=bool(active),
        approved=approved_def is not None and str(approved_def) == current,
        next_run_at=None if next_run is None else str(next_run),
    )
