import asyncio
import sqlite3
from pathlib import Path
from typing import Any

import pytest

from jarbas.automations.model import (
    AutomationError,
    AutomationRepository,
    DailySchedule,
    EngineStep,
    ScriptStep,
    ToolStep,
)
from jarbas.automations.runner import AutomationRunner
from jarbas.engines.base import Done, EngineQuotaExceeded, TextDelta
from jarbas.engines.fake import FakeEngine
from jarbas.engines.router import EngineRouter
from jarbas.storage.db import Database
from jarbas.tools.registry import ToolError, ToolRegistry

SCHEDULE = DailySchedule(("09:00",))


class _Ferramentas:
    """Ferramentas falsas com registro próprio: gravam as chamadas e podem falhar."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.fail_on: set[str] = set()

    def registry(self) -> ToolRegistry:
        registry = ToolRegistry()

        def run_script(name: str, args: str = "") -> str:
            # Como o `run_script` real: só scripts cadastrados rodam.
            if name not in {"relatorio"}:
                raise ToolError(f"script não cadastrado: {name}")
            self._record("run_script", {"name": name, "args": args})
            return f"script {name} ok"

        def get_time() -> str:
            self._record("get_time", {})
            return "15h42"

        def list_dir(path: str) -> str:
            self._record("list_dir", {"path": path})
            if path in self.fail_on:
                raise ToolError(f"pasta fora das permitidas: {path}")
            return "3 itens"

        registry.add(run_script, "script", name="run_script")
        registry.add(get_time, "hora")
        registry.add(list_dir, "lista")
        return registry

    def _record(self, name: str, args: dict[str, Any]) -> None:
        self.calls.append((name, args))


def _setup(
    tmp_path: Path,
    *,
    primary: FakeEngine | None = None,
    fallback: FakeEngine | None = None,
    env: dict[str, str] | None = None,
) -> tuple[AutomationRepository, AutomationRunner, _Ferramentas, sqlite3.Connection]:
    db = Database(tmp_path / "jarbas.sqlite3")
    conn = db.connect()
    db.upgrade(conn)
    ferramentas = _Ferramentas()
    registry = ferramentas.registry()
    router = EngineRouter(
        primary=primary or FakeEngine(name="claude"),
        fallback=fallback,
        mode="auto",
    )
    runner = AutomationRunner(conn, registry, router, env=env or {})
    return AutomationRepository(conn), runner, ferramentas, conn


def _resposta(texto: str) -> list[Any]:
    return [TextDelta(texto), Done()]


def test_sucesso_roda_passos_em_ordem_e_registra_log(tmp_path: Path) -> None:
    primary = FakeEngine(name="claude", script=[_resposta("resumo pronto")])
    repo, runner, ferramentas, _ = _setup(tmp_path, primary=primary)
    auto = repo.approve(
        repo.create(
            "Relatório",
            (
                ScriptStep("relatorio", ("--semana", "atual")),
                ToolStep("list_dir", {"path": "docs"}),
                EngineStep("Resuma em duas frases."),
            ),
            SCHEDULE,
        ).id
    )

    record = asyncio.run(runner.run(auto.id, origin="agendada"))

    assert [name for name, _ in ferramentas.calls] == ["run_script", "list_dir"]
    assert ferramentas.calls[0][1] == {"name": "relatorio", "args": "--semana atual"}
    assert len(primary.calls) == 1
    assert record.status == "ok"
    assert record.failed_step is None
    assert record.summary == "resumo pronto"
    assert record.origin == "agendada"
    assert record.finished_at is not None
    assert [(u.step, u.engine) for u in record.engines] == [(3, "claude")]


def test_falha_de_passo_para_os_seguintes(tmp_path: Path) -> None:
    repo, runner, ferramentas, _ = _setup(tmp_path)
    ferramentas.fail_on.add("docs")
    auto = repo.approve(
        repo.create(
            "A",
            (
                ToolStep("get_time", {}),
                ToolStep("list_dir", {"path": "docs"}),
                ToolStep("get_time", {}),
            ),
            SCHEDULE,
        ).id
    )

    record = asyncio.run(runner.run(auto.id))

    assert record.status == "falhou"
    assert record.failed_step == 2
    assert "pasta fora das permitidas" in record.summary
    assert [name for name, _ in ferramentas.calls] == ["get_time", "list_dir"]


def test_troca_para_motor_reserva_no_meio_da_execucao(tmp_path: Path) -> None:
    primary = FakeEngine(name="claude", script=[EngineQuotaExceeded("cota")])
    fallback = FakeEngine(name="gemini", script=[_resposta("primeiro"), _resposta("segundo")])
    repo, runner, ferramentas, _ = _setup(tmp_path, primary=primary, fallback=fallback)
    auto = repo.approve(
        repo.create(
            "A",
            (
                EngineStep("primeira pergunta"),
                ToolStep("get_time", {}),
                EngineStep("segunda pergunta"),
            ),
            SCHEDULE,
        ).id
    )

    record = asyncio.run(runner.run(auto.id))

    assert record.status == "ok"
    assert record.summary == "segundo"
    assert [(u.step, u.engine) for u in record.engines] == [(1, "gemini"), (3, "gemini")]
    assert len(primary.calls) == 1  # o Claude esgotado não é chamado de novo
    assert len(fallback.calls) == 2
    assert [name for name, _ in ferramentas.calls] == ["get_time"]


def test_sem_aprovacao_nada_roda_e_o_log_diz_aguardando(tmp_path: Path) -> None:
    primary = FakeEngine(name="claude")
    repo, runner, ferramentas, _ = _setup(tmp_path, primary=primary)
    auto = repo.create("A", (ToolStep("get_time", {}),), SCHEDULE)

    record = asyncio.run(runner.run(auto.id))

    assert record.status == "aguardando aprovação"
    assert ferramentas.calls == []
    assert primary.calls == []


def test_mudanca_depois_da_aprovacao_nao_roda_ate_nova_aprovacao(tmp_path: Path) -> None:
    repo, runner, ferramentas, _ = _setup(tmp_path)
    auto = repo.approve(repo.create("A", (ToolStep("get_time", {}),), SCHEDULE).id)
    repo.update(auto.id, "A", (ToolStep("list_dir", {"path": "x"}),), SCHEDULE)

    record = asyncio.run(runner.run(auto.id))

    assert record.status == "aguardando aprovação"
    assert ferramentas.calls == []


def test_segredo_ausente_falha_antes_de_rodar_sem_mostrar_valor(tmp_path: Path) -> None:
    repo, runner, ferramentas, _ = _setup(tmp_path, env={})
    auto = repo.approve(
        repo.create("A", (ToolStep("get_time", {}),), SCHEDULE, ("RELATORIO_TOKEN",)).id
    )

    record = asyncio.run(runner.run(auto.id))

    assert record.status == "falhou"
    assert record.failed_step == 1
    assert "RELATORIO_TOKEN" in record.summary
    assert ferramentas.calls == []


def test_segredo_presente_nunca_aparece_no_log(tmp_path: Path) -> None:
    valor = "valor-secreto-de-teste-123"
    repo, runner, _, conn = _setup(tmp_path, env={"RELATORIO_TOKEN": valor})
    auto = repo.approve(
        repo.create("A", (ToolStep("get_time", {}),), SCHEDULE, ("RELATORIO_TOKEN",)).id
    )

    record = asyncio.run(runner.run(auto.id))

    assert record.status == "ok"
    guardado = conn.execute("SELECT * FROM automation_runs").fetchall()
    assert valor not in str(guardado)
    assert valor not in record.summary


def test_script_nao_cadastrado_falha_sem_executar(tmp_path: Path) -> None:
    repo, runner, _, _ = _setup(tmp_path)
    auto = repo.approve(repo.create("A", (ScriptStep("nao_existe"),), SCHEDULE).id)

    record = asyncio.run(runner.run(auto.id))

    assert record.status == "falhou"
    assert record.failed_step == 1


def test_origem_manual_e_perdida_ficam_no_log(tmp_path: Path) -> None:
    repo, runner, _, _ = _setup(tmp_path)
    auto = repo.approve(repo.create("A", (ToolStep("get_time", {}),), SCHEDULE).id)

    manual = asyncio.run(runner.run(auto.id, origin="manual"))
    perdida = asyncio.run(runner.run(auto.id, origin="perdida"))

    assert manual.origin == "manual"
    assert perdida.origin == "perdida"
    assert [r.origin for r in runner.list_runs(auto.id)] == ["perdida", "manual"]


def test_automacao_inexistente_e_recusada(tmp_path: Path) -> None:
    _, runner, _, _ = _setup(tmp_path)

    with pytest.raises(AutomationError, match="não existe"):
        asyncio.run(runner.run(999))
