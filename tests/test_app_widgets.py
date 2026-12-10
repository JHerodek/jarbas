"""Painel e widgets montados como no app: voz, motores e thread da interface (F5-T09)."""

import asyncio
import sqlite3
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import QCoreApplication

from jarbas.app import build_registry
from jarbas.config import Config
from jarbas.storage.db import Database
from jarbas.ui.dispatch import UiDispatcher
from jarbas.voice.commands import VoiceRouter
from jarbas.widgets.assembly import build_widget_panel
from jarbas.widgets.pomodoro import PomodoroWidget

START = datetime(2026, 12, 10, 15, 0, 0, tzinfo=UTC)


class SimulatedClock:
    def __init__(self) -> None:
        self.moment = START

    def __call__(self) -> datetime:
        return self.moment

    def advance(self, seconds: float) -> None:
        self.moment = self.moment + timedelta(seconds=seconds)


class FakeSpeaker:
    def __init__(self) -> None:
        self.said: list[str] = []

    async def say(self, text: str, voice: str | None = None) -> None:
        self.said.append(text)


@pytest.fixture
def conn(tmp_path: Path) -> sqlite3.Connection:
    db = Database(tmp_path / "jarbas.sqlite3")
    connection = db.connect()
    db.upgrade(connection)
    return connection


def _montado(
    tmp_path: Path, conn: sqlite3.Connection, speaker: FakeSpeaker, clock: SimulatedClock
) -> Any:
    config = Config(allowed_folders=[str(tmp_path)])
    dispatcher = UiDispatcher()
    panel = build_widget_panel([tmp_path], conn, speaker, pomodoro_clock=clock)  # type: ignore[arg-type]
    registry = build_registry(config, panel, dispatcher.call)
    return panel, VoiceRouter(registry), dispatcher, registry


def test_abre_o_pomodoro_e_fecha_todos_por_voz(
    qapp: object, tmp_path: Path, conn: sqlite3.Connection
) -> None:
    panel, router, _, _ = _montado(tmp_path, conn, FakeSpeaker(), SimulatedClock())

    asyncio.run(router.route("abre o pomodoro"))
    assert panel.is_open("pomodoro")

    asyncio.run(router.route("feche todos os widgets"))
    assert panel.open_ids() == []


def test_ferramenta_chamada_de_outra_thread_muda_o_painel_so_na_thread_da_interface(
    qapp: object, tmp_path: Path, conn: sqlite3.Connection
) -> None:
    panel, _, _, registry = _montado(tmp_path, conn, FakeSpeaker(), SimulatedClock())
    threads_da_mudanca: list[str] = []
    panel.changed.connect(lambda: threads_da_mudanca.append(threading.current_thread().name))

    worker = threading.Thread(
        target=lambda: registry.call("open_widget", {"name": "relogio"}), name="motor"
    )
    worker.start()
    _espera_eventos(worker)
    worker.join(timeout=5)

    assert panel.is_open("relogio")
    assert threads_da_mudanca
    assert set(threads_da_mudanca) == {threading.current_thread().name}


def test_fim_de_etapa_do_pomodoro_gera_fala(
    qapp: object, tmp_path: Path, conn: sqlite3.Connection
) -> None:
    speaker = FakeSpeaker()
    clock = SimulatedClock()
    panel, _, _, _ = _montado(tmp_path, conn, speaker, clock)
    pomodoro = panel.widget("pomodoro")
    assert isinstance(pomodoro, PomodoroWidget)

    async def uma_etapa() -> None:
        pomodoro.start()
        clock.advance(25 * 60)
        pomodoro.tick()
        await asyncio.sleep(0)

    asyncio.run(uma_etapa())

    assert speaker.said == ["Foco concluído. Hora de uma pausa curta."]


def _espera_eventos(worker: threading.Thread, limite: float = 5.0) -> None:
    fim = time.monotonic() + limite
    while worker.is_alive() and time.monotonic() < fim:
        QCoreApplication.processEvents()
        time.sleep(0.001)
