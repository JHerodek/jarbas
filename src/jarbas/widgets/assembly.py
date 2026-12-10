"""Monta o painel com os widgets do app (specs/widgets/panel/spec.md).

Fica fora de `app.py` para ser testável sem a janela. Os widgets recebem o que precisam:
a pasta permitida (editor e terminal), o banco (posições e histórico do pomodoro) e a fala
(o aviso do pomodoro vai ao `Speaker` existente, sem bloquear a interface).
"""

import asyncio
import logging
import sqlite3
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path

from jarbas.storage.pomodoro_steps import PomodoroStepRepository
from jarbas.storage.widget_positions import WidgetPositionRepository
from jarbas.voice.tts import Speaker
from jarbas.widgets.calculator import CalculatorWidget
from jarbas.widgets.clock import ClockWidget
from jarbas.widgets.markdown_editor import MarkdownEditorWidget
from jarbas.widgets.panel import WidgetPanel
from jarbas.widgets.pomodoro import PomodoroSettings, PomodoroWidget, utc_now
from jarbas.widgets.terminal import TerminalWidget

log = logging.getLogger(__name__)


def build_widget_panel(
    folders: Sequence[Path],
    conn: sqlite3.Connection,
    speaker: Speaker,
    now: Callable[[], datetime] = datetime.now,
    pomodoro_clock: Callable[[], datetime] = utc_now,
    pomodoro_settings: PomodoroSettings | None = None,
) -> WidgetPanel:
    """Cria o painel com os cinco widgets. Deve ser chamado na thread da interface."""
    pending: set[asyncio.Future[None]] = set()

    def announce(phrase: str) -> None:
        # Chamado de dentro do tick do pomodoro, no loop da interface: a fala roda como tarefa.
        task = asyncio.ensure_future(speaker.say(phrase))
        pending.add(task)
        task.add_done_callback(_finished)

    def _finished(task: asyncio.Future[None]) -> None:
        pending.discard(task)
        if not task.cancelled() and task.exception() is not None:
            log.warning("aviso do pomodoro não foi falado: %s", task.exception())

    widgets = [
        ClockWidget(now),
        CalculatorWidget(),
        PomodoroWidget(PomodoroStepRepository(conn), announce, pomodoro_clock, pomodoro_settings),
        MarkdownEditorWidget(folders),
        TerminalWidget(folders),
    ]
    return WidgetPanel(widgets, WidgetPositionRepository(conn))
