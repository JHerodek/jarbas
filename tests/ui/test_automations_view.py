"""Tela de automações: listar, criar, aprovar, pausar, rodar agora e ver o log.

O motor é falso e nada vai à rede. A execução manual é guardada numa lista e rodada
aqui mesmo, para o teste ver o resultado no log.
"""

import asyncio
from collections.abc import Coroutine
from pathlib import Path
from typing import Any

import pytest
from pytestqt.qtbot import QtBot

from jarbas.automations.model import (
    AutomationError,
    AutomationRepository,
    DailySchedule,
    IntervalSchedule,
    MonthlySchedule,
    Schedule,
    WeeklySchedule,
)
from jarbas.automations.runner import AutomationRunner
from jarbas.automations.scheduler import AutomationScheduler
from jarbas.engines.base import Done, TextDelta
from jarbas.engines.fake import FakeEngine
from jarbas.engines.router import EngineRouter
from jarbas.storage.db import Database
from jarbas.tools.registry import ToolRegistry
from jarbas.ui.automations_view import AutomationsController, parse_schedule


class _Painel:
    def __init__(self, tmp_path: Path) -> None:
        db = Database(tmp_path / "jarbas.sqlite3")
        self.conn = db.connect()
        db.upgrade(self.conn)
        self.repo = AutomationRepository(self.conn)
        self.engine = FakeEngine(name="claude", script=[[TextDelta("resumo do dia"), Done()]])
        router = EngineRouter(primary=self.engine, fallback=None, mode="auto")
        self.runner = AutomationRunner(self.conn, ToolRegistry(), router, env={})
        self.scheduler = AutomationScheduler(self.conn, self.runner)
        self.pendentes: list[Coroutine[Any, Any, object]] = []
        self.controller = AutomationsController(
            self.repo,
            self.scheduler,
            self.runner,
            spawn=self.pendentes.append,  # type: ignore[arg-type]
        )

    def rodar_pendentes(self) -> None:
        async def todas() -> None:
            for corrotina in self.pendentes:
                await corrotina

        asyncio.run(todas())
        self.pendentes.clear()


@pytest.fixture
def painel(qtbot: QtBot, tmp_path: Path) -> _Painel:
    return _Painel(tmp_path)


def test_criar_listar_e_aprovar(painel: _Painel) -> None:
    auto_id = painel.controller.create("Resumo", "Resuma o dia.", "diaria", "09:00, 18:00")

    lista = painel.controller.automations()
    assert [(a["id"], a["name"]) for a in lista] == [(auto_id, "Resumo")]
    assert lista[0]["status"] == "Aguardando aprovação"
    assert lista[0]["schedule"] == "Todo dia às 09:00 e 18:00"

    painel.controller.approve(auto_id)

    aprovada = painel.controller.automations()[0]
    assert aprovada["status"] == "Ativa"
    assert aprovada["next_run"] != "—"
    assert "aprovada" in painel.controller.message


def test_pausar_e_religar(painel: _Painel) -> None:
    auto_id = painel.controller.create("A", "Oi.", "diaria", "09:00")
    painel.controller.approve(auto_id)

    painel.controller.toggle_active(auto_id)
    assert painel.controller.automations()[0]["status"] == "Pausada"
    assert painel.controller.automations()[0]["next_run"] == "—"

    painel.controller.toggle_active(auto_id)
    assert painel.controller.automations()[0]["status"] == "Ativa"


def test_rodar_agora_gera_execucao_manual_no_log(painel: _Painel) -> None:
    auto_id = painel.controller.create("A", "Resuma o dia.", "diaria", "09:00")
    painel.controller.approve(auto_id)

    painel.controller.run_now(auto_id)
    assert painel.engine.calls == []  # só foi pedido; ainda não rodou
    painel.rodar_pendentes()

    registro = painel.controller.log(auto_id)
    assert len(registro) == 1
    assert registro[0]["origin"] == "manual"
    assert registro[0]["status"] == "deu certo"
    assert registro[0]["summary"] == "resumo do dia"


def test_rodar_agora_sem_aprovacao_registra_aguardando(painel: _Painel) -> None:
    auto_id = painel.controller.create("A", "Oi.", "diaria", "09:00")

    painel.controller.run_now(auto_id)
    painel.rodar_pendentes()

    assert painel.controller.log(auto_id)[0]["status"] == "aguardando aprovação"
    assert painel.engine.calls == []


def test_agenda_invalida_nao_cria_e_mostra_mensagem(painel: _Painel) -> None:
    resultado = painel.controller.create("A", "Oi.", "diaria", "10:00, 11:00, 12:00, 13:00")

    assert resultado == 0
    assert painel.controller.automations() == []
    assert "1 a 3 horários" in painel.controller.message


def test_sinal_changed_sai_a_cada_mudanca(painel: _Painel, qtbot: QtBot) -> None:
    vezes: list[int] = []
    painel.controller.changed.connect(lambda: vezes.append(1))

    auto_id = painel.controller.create("A", "Oi.", "diaria", "09:00")
    painel.controller.approve(auto_id)
    painel.controller.toggle_active(auto_id)

    assert len(vezes) == 3


def test_automacao_que_nao_existe_mostra_mensagem(painel: _Painel) -> None:
    painel.controller.toggle_active(999)
    painel.controller.run_now(999)

    assert "não existe" in painel.controller.message
    assert painel.pendentes == []


@pytest.mark.parametrize(
    ("kind", "times", "days", "interval", "esperado"),
    [
        ("diaria", "09:00, 18:00", "", "", DailySchedule(("09:00", "18:00"))),
        ("semanal", "08:00", "seg, qua", "", WeeklySchedule((1, 3), ("08:00",))),
        ("mensal", "07:00", "1", "", MonthlySchedule(1, ("07:00",))),
        ("intervalo", "", "", "120", IntervalSchedule(120)),
    ],
)
def test_formulario_monta_a_agenda(
    kind: str, times: str, days: str, interval: str, esperado: Schedule
) -> None:
    assert parse_schedule(kind, times, days, interval) == esperado


@pytest.mark.parametrize(
    ("kind", "times", "days", "interval"),
    [
        ("mensal", "07:00", "29", ""),
        ("mensal", "07:00", "abc", ""),
        ("semanal", "08:00", "funday", ""),
        ("semanal", "08:00", "", ""),
        ("intervalo", "", "", "10"),
        ("intervalo", "", "", "dez"),
        ("diaria", "", "", ""),
    ],
)
def test_formulario_recusa_agenda_invalida(kind: str, times: str, days: str, interval: str) -> None:
    with pytest.raises(AutomationError):
        parse_schedule(kind, times, days, interval)
