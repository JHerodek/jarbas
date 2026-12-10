"""Automações montadas como no app: o agendador dispara e a tela é avisada (F6-T07).

Motor e relógio são simulados; o banco fica em `tmp_path`.
"""

import asyncio
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from jarbas.app import build_automations
from jarbas.engines.base import Done, TextDelta
from jarbas.engines.fake import FakeEngine
from jarbas.engines.router import EngineRouter
from jarbas.storage.db import Database
from jarbas.tools.registry import ToolRegistry

TZ = timezone(timedelta(hours=-3))


class _Relogio:
    def __init__(self) -> None:
        self.agora = datetime(2026, 12, 10, 8, 0, tzinfo=TZ)

    def __call__(self) -> datetime:
        return self.agora


@pytest.fixture
def conn(tmp_path: Path) -> sqlite3.Connection:
    db = Database(tmp_path / "jarbas.sqlite3")
    connection = db.connect()
    db.upgrade(connection)
    return connection


def test_agendador_dispara_pelo_motor_do_app_e_avisa_a_tela(
    qapp: Any, conn: sqlite3.Connection
) -> None:
    motor = FakeEngine(name="claude", script=[[TextDelta("feito"), Done()]])
    relogio = _Relogio()
    scheduler, controller = build_automations(
        conn,
        ToolRegistry(),
        EngineRouter(primary=motor, fallback=None, mode="auto"),
        env={},
        clock=relogio,
    )
    avisos: list[int] = []
    controller.changed.connect(lambda: avisos.append(1))

    auto_id = controller.create("Resumo", "Resuma o dia.", "diaria", "09:00")
    controller.approve(auto_id)
    avisos.clear()

    relogio.agora = datetime(2026, 12, 10, 9, 0, 20, tzinfo=TZ)
    assert asyncio.run(scheduler.tick()) == 1

    assert len(motor.calls) == 1  # o mesmo roteador do chat atendeu a automação
    assert controller.log(auto_id)[0]["origin"] == "no horário"
    assert controller.log(auto_id)[0]["status"] == "deu certo"
    assert avisos  # a tela foi avisada e relê a lista e o log


def test_agendador_so_dispara_depois_do_start(qapp: Any, conn: sqlite3.Connection) -> None:
    scheduler, _ = build_automations(
        conn, ToolRegistry(), EngineRouter(primary=FakeEngine(), fallback=None), env={}
    )

    assert scheduler.is_running is False
