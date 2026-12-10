"""Executor das automações: roda os passos em ordem e grava o log de cada execução.

- Só roda a versão aprovada pelo usuário; sem aprovação, a execução é registrada como
  `aguardando aprovação` e nada roda.
- Segredos são variáveis de ambiente: se faltar alguma, o passo 1 falha antes de rodar,
  e a mensagem traz só o nome da variável.
- Passos rodam em ordem. Na primeira falha, os seguintes não rodam.
- Passo de motor usa o roteador de motores; passo de script e de ferramenta usa o registro.
  Nada disso passa por shell aqui: o `run_script` do registro já é sem shell.
- Uma automação roda uma execução por vez.
"""

import asyncio
import json
import os
import sqlite3
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, cast

from jarbas.automations.model import (
    Automation,
    AutomationError,
    AutomationRepository,
    EngineStep,
    ScriptStep,
    Step,
    ToolStep,
)
from jarbas.engines.base import Message, TextDelta
from jarbas.engines.router import EngineRouter
from jarbas.tools.registry import ToolRegistry

Origin = Literal["agendada", "perdida", "manual"]
Status = Literal["ok", "falhou", "aguardando aprovação"]

MAX_SUMMARY_CHARS = 500


@dataclass(frozen=True)
class EngineUse:
    step: int  # número do passo, a partir de 1
    engine: str


@dataclass(frozen=True)
class RunRecord:
    id: int
    automation_id: int
    started_at: str
    finished_at: str | None
    status: Status | None  # None enquanto a execução está em andamento
    origin: Origin
    failed_step: int | None
    engines: tuple[EngineUse, ...]
    summary: str


def _utc_now() -> datetime:
    return datetime.now(UTC)


class AutomationRunner:
    def __init__(
        self,
        conn: sqlite3.Connection,
        registry: ToolRegistry,
        router: EngineRouter,
        *,
        clock: Callable[[], datetime] = _utc_now,
        env: Mapping[str, str] | None = None,
    ) -> None:
        self._conn = conn
        self._repo = AutomationRepository(conn)
        self._registry = registry
        self._router = router
        self._clock = clock
        # Injetado nos testes; no app, é o ambiente do processo (onde ficam os segredos).
        self._env: Mapping[str, str] = os.environ if env is None else env
        self._locks: dict[int, asyncio.Lock] = {}

    async def run(self, automation_id: int, origin: Origin = "agendada") -> RunRecord:
        """Roda a automação e devolve o registro gravado no log."""
        lock = self._locks.setdefault(automation_id, asyncio.Lock())
        async with lock:
            auto = self._repo.get(automation_id)
            if auto is None:
                raise AutomationError(f"automação {automation_id} não existe")
            return await self._run_locked(automation_id, origin, auto)

    async def _run_locked(self, automation_id: int, origin: Origin, auto: Automation) -> RunRecord:
        run_id = self._open(automation_id, origin)

        if not auto.approved:
            return self._close(
                run_id,
                "aguardando aprovação",
                None,
                (),
                "versão atual não foi aprovada; nenhum passo rodou",
            )

        missing = [name for name in auto.secret_env if not self._env.get(name)]
        if missing:
            return self._close(
                run_id,
                "falhou",
                1,
                (),
                f"variável de ambiente ausente: {', '.join(missing)}",
            )

        engines: list[EngineUse] = []
        last_output = ""
        for number, step in enumerate(auto.steps, start=1):
            try:
                output, engine = await self._run_step(step)
            except Exception as exc:  # uma falha de passo nunca derruba o agendador
                return self._close(
                    run_id, "falhou", number, tuple(engines), f"passo {number}: {exc}"
                )
            if engine is not None:
                engines.append(EngineUse(number, engine))
            last_output = output

        return self._close(run_id, "ok", None, tuple(engines), last_output)

    async def _run_step(self, step: Step) -> tuple[str, str | None]:
        """Roda um passo. Devolve a saída e, se for passo de motor, o nome do motor."""
        match step:
            case ScriptStep(script=script, args=args):
                # `run_script` do registro: argumentos viram texto, sem shell.
                output = await asyncio.to_thread(
                    self._registry.call, "run_script", {"name": script, "args": " ".join(args)}
                )
                return str(output), None
            case ToolStep(tool=tool, args=args):
                output = await asyncio.to_thread(self._registry.call, tool, dict(args))
                return str(output), None
            case EngineStep(prompt=prompt):
                return await self._run_engine(prompt)

    async def _run_engine(self, prompt: str) -> tuple[str, str | None]:
        # O motor executa as próprias chamadas de ferramenta; aqui só juntamos o texto.
        parts: list[str] = []
        specs = self._registry.specs()
        async for event in self._router.reply([Message("user", prompt)], specs):
            if isinstance(event, TextDelta):
                parts.append(event.text)
        return "".join(parts), self._router.last_engine or "desconhecido"

    # --- log --------------------------------------------------------------

    def _now(self) -> str:
        return self._clock().astimezone(UTC).isoformat(timespec="seconds")

    def _open(self, automation_id: int, origin: Origin) -> int:
        cursor = self._conn.execute(
            "INSERT INTO automation_runs (automation_id, started_at, origin) VALUES (?, ?, ?)",
            (automation_id, self._now(), origin),
        )
        return int(cursor.lastrowid or 0)

    def _close(
        self,
        run_id: int,
        status: Status,
        failed_step: int | None,
        engines: tuple[EngineUse, ...],
        summary: str,
    ) -> RunRecord:
        self._conn.execute(
            "UPDATE automation_runs SET finished_at = ?, status = ?, failed_step = ?, "
            "engines = ?, summary = ? WHERE id = ?",
            (
                self._now(),
                status,
                failed_step,
                json.dumps([{"step": e.step, "engine": e.engine} for e in engines]),
                summary[:MAX_SUMMARY_CHARS],
                run_id,
            ),
        )
        return self.get_run(run_id)

    def get_run(self, run_id: int) -> RunRecord:
        row = self._conn.execute(
            "SELECT id, automation_id, started_at, finished_at, status, origin, failed_step, "
            "engines, summary FROM automation_runs WHERE id = ?",
            (run_id,),
        ).fetchone()
        if row is None:
            raise AutomationError(f"execução {run_id} não existe")
        return _run_from_row(row)

    def list_runs(self, automation_id: int) -> list[RunRecord]:
        """Log de uma automação, da execução mais recente para a mais antiga."""
        rows = self._conn.execute(
            "SELECT id, automation_id, started_at, finished_at, status, origin, failed_step, "
            "engines, summary FROM automation_runs WHERE automation_id = ? ORDER BY id DESC",
            (automation_id,),
        ).fetchall()
        return [_run_from_row(row) for row in rows]


def _run_from_row(row: tuple[Any, ...]) -> RunRecord:
    (
        run_id,
        automation_id,
        started_at,
        finished_at,
        status,
        origin,
        failed_step,
        engines,
        summary,
    ) = row
    uses = json.loads(str(engines))
    return RunRecord(
        id=int(run_id),
        automation_id=int(automation_id),
        started_at=str(started_at),
        finished_at=None if finished_at is None else str(finished_at),
        status=None if status is None else cast(Status, str(status)),
        origin=cast(Origin, str(origin)),
        failed_step=None if failed_step is None else int(failed_step),
        engines=tuple(EngineUse(int(u["step"]), str(u["engine"])) for u in uses),
        summary=str(summary),
    )
