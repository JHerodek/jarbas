"""Exemplo de relatório semanal: dados sintéticos em `tmp_path`, sem motor real.

O motor aqui é um falso que usa as ferramentas de arquivo de verdade, como um motor faria.
O que se prova é o caminho todo: definição do exemplo, escopo das pastas, execução pelo
executor e o arquivo gravado com o conteúdo esperado.
"""

import asyncio
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime
from pathlib import Path

import pytest

from jarbas.automations.examples.relatorio_semanal import NAME, REPORT_FILE, build
from jarbas.automations.model import AutomationError, AutomationRepository, WeeklySchedule
from jarbas.automations.runner import AutomationRunner
from jarbas.automations.scheduler import next_occurrence
from jarbas.engines.base import Done, EngineEvent, Message, TextDelta, ToolSpec
from jarbas.engines.router import EngineRouter
from jarbas.storage.db import Database
from jarbas.tools.files import build_file_tools
from jarbas.tools.registry import ToolRegistry


class _MotorFalsoComFerramentas:
    """Faz o que um motor faria: lista a origem e grava o relatório com as ferramentas."""

    name = "claude"

    def __init__(self, registry: ToolRegistry, origem: Path, destino: Path) -> None:
        self._registry = registry
        self._origem = origem
        self._destino = destino
        self.prompts: list[str] = []

    async def reply(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> AsyncIterator[EngineEvent]:
        self.prompts.append(messages[-1].content)
        itens = self._registry.call("list_dir", {"path": str(self._origem)})
        self._registry.call(
            "write_file",
            {
                "path": str(self._destino / REPORT_FILE),
                "content": f"# Relatório semanal\n\nItens na pasta: {len(itens)}\n",
            },
        )
        yield TextDelta("Gravei o relatório em " + str(self._destino / REPORT_FILE) + ".")
        yield Done()


def _pastas(tmp_path: Path) -> tuple[Path, Path, Path]:
    permitida = tmp_path / "permitida"
    origem = permitida / "trabalho"
    destino = permitida / "relatorios"
    origem.mkdir(parents=True)
    destino.mkdir()
    for nome in ("ata.md", "planilha.csv", "rascunho.txt"):
        (origem / nome).write_text("dado sintético", encoding="utf-8")
    return permitida, origem, destino


def test_definicao_usa_passo_de_motor_e_agenda_semanal_de_segunda(tmp_path: Path) -> None:
    permitida, origem, destino = _pastas(tmp_path)

    nome, passos, agenda = build(origem, destino, [permitida])

    assert nome == NAME
    assert len(passos) == 1
    assert str(destino.resolve() / REPORT_FILE) in passos[0].prompt  # type: ignore[union-attr]
    assert agenda == WeeklySchedule((1,), ("08:00",))
    # Quinta-feira 10/12/2026: a próxima execução é segunda 14/12 às 8h.
    quinta = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)
    assert next_occurrence(agenda, quinta) == datetime(2026, 12, 14, 8, 0, tzinfo=UTC)


def test_pasta_fora_das_permitidas_e_recusada(tmp_path: Path) -> None:
    permitida, origem, _ = _pastas(tmp_path)
    fora = tmp_path / "fora"
    fora.mkdir()

    with pytest.raises(AutomationError):
        build(origem, fora, [permitida])


def test_executa_pelo_executor_e_grava_o_relatorio_esperado(tmp_path: Path) -> None:
    permitida, origem, destino = _pastas(tmp_path)
    db = Database(tmp_path / "jarbas.sqlite3")
    conn = db.connect()
    db.upgrade(conn)
    registry = build_file_tools(ToolRegistry(), [permitida])
    motor = _MotorFalsoComFerramentas(registry, origem, destino)
    runner = AutomationRunner(
        conn,
        registry,
        EngineRouter(primary=motor, fallback=None, mode="auto"),
        env={},
    )
    repo = AutomationRepository(conn)
    nome, passos, agenda = build(origem, destino, [permitida])
    auto = repo.approve(repo.create(nome, passos, agenda).id)

    record = asyncio.run(runner.run(auto.id, origin="agendada"))

    assert record.status == "ok"
    assert record.summary.startswith("Gravei o relatório")
    gravado = (destino / REPORT_FILE).read_text(encoding="utf-8")
    assert gravado == "# Relatório semanal\n\nItens na pasta: 3\n"
    assert len(motor.prompts) == 1
    conn.close()


def test_sem_aprovacao_o_exemplo_nao_grava_nada(tmp_path: Path) -> None:
    permitida, origem, destino = _pastas(tmp_path)
    db = Database(tmp_path / "jarbas.sqlite3")
    conn = db.connect()
    db.upgrade(conn)
    registry = build_file_tools(ToolRegistry(), [permitida])
    motor = _MotorFalsoComFerramentas(registry, origem, destino)
    runner = AutomationRunner(
        conn, registry, EngineRouter(primary=motor, fallback=None, mode="auto"), env={}
    )
    repo = AutomationRepository(conn)
    nome, passos, agenda = build(origem, destino, [permitida])
    auto = repo.create(nome, passos, agenda)

    record = asyncio.run(runner.run(auto.id))

    assert record.status == "aguardando aprovação"
    assert not (destino / REPORT_FILE).exists()
    assert motor.prompts == []
    conn.close()
