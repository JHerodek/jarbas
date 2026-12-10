"""Pomodoro do painel (specs/widgets/pomodoro/spec.md).

Um ciclo tem 4 focos, cada um seguido de pausa curta, e uma pausa longa depois do
último foco. O tempo é contado pelo relógio injetado (`now`), então o teste anda o
tempo sem esperar. Cada etapa concluída vai ao histórico e gera um aviso falado.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol

from jarbas.config import (
    DEFAULT_POMODORO_FOCUS_BEFORE_LONG_BREAK,
    DEFAULT_POMODORO_FOCUS_MINUTES,
    DEFAULT_POMODORO_LONG_BREAK_MINUTES,
    DEFAULT_POMODORO_SHORT_BREAK_MINUTES,
    ConfigError,
    check_positive_int,
)
from jarbas.voice.tts import SpeechError
from jarbas.widgets.base import Widget

FOCUS = "foco"
SHORT_BREAK = "pausa curta"
LONG_BREAK = "pausa longa"

ANNOUNCEMENTS = {
    FOCUS: "Foco concluído. Hora de uma pausa curta.",
    SHORT_BREAK: "Pausa encerrada. Vamos ao foco.",
    LONG_BREAK: "Pausa longa encerrada. Vamos começar outro ciclo.",
}
LONG_BREAK_ANNOUNCEMENT = "Foco concluído. Hora de uma pausa longa."


class PomodoroError(ValueError):
    """Ajuste recusado pelo pomodoro. A mensagem já está em pt-BR para a tela."""


@dataclass(frozen=True)
class PomodoroSettings:
    focus_minutes: int = DEFAULT_POMODORO_FOCUS_MINUTES
    short_break_minutes: int = DEFAULT_POMODORO_SHORT_BREAK_MINUTES
    long_break_minutes: int = DEFAULT_POMODORO_LONG_BREAK_MINUTES
    focus_before_long_break: int = DEFAULT_POMODORO_FOCUS_BEFORE_LONG_BREAK


def parse_settings(focus: str, short: str, long: str, count: str) -> PomodoroSettings:
    """Lê os quatro campos da tela. Valor vazio, texto, zero ou negativo levanta PomodoroError."""
    fields = (
        ("Foco (minutos)", focus),
        ("Pausa curta (minutos)", short),
        ("Pausa longa (minutos)", long),
        ("Focos até a pausa longa", count),
    )
    values: list[int] = []
    for label, text in fields:
        try:
            number: object = int(text.strip())
        except ValueError:
            number = None
        try:
            values.append(check_positive_int(label, number))
        except ConfigError as error:
            raise PomodoroError(str(error)) from None
    return PomodoroSettings(*values)


class StepStore(Protocol):
    def add(self, kind: str, duration_seconds: int, ended_at: str) -> None: ...


Announce = Callable[[str], None]


class PomodoroWidget(Widget):
    widget_id = "pomodoro"
    title = "Pomodoro"
    width = 300
    height = 360

    def __init__(
        self,
        steps: StepStore,
        announce: Announce,
        now: Callable[[], datetime],
        settings: PomodoroSettings | None = None,
    ) -> None:
        self._steps = steps
        self._announce = announce
        self._now = now
        self.settings = settings or PomodoroSettings()
        self.cycle_count = 0
        self.message = ""
        self._index = 0  # posição na sequência do ciclo
        self._started_at: datetime | None = None  # início da etapa atual
        self._paused_elapsed = 0.0  # segundos já gastos quando pausado
        self._running = False

    @property
    def running(self) -> bool:
        return self._running

    def set_settings(self, settings: PomodoroSettings) -> None:
        """Troca os tempos e zera o ciclo atual. Não muda com o relógio andando."""
        if self._running:
            raise PomodoroError("Pare o pomodoro antes de mudar os tempos.")
        self.settings = settings
        self.reset()

    @property
    def current_kind(self) -> str:
        return self._sequence()[self._index % len(self._sequence())]

    def _sequence(self) -> list[str]:
        """Etapas de um ciclo: foco, pausa curta, ..., foco, pausa longa."""
        seq: list[str] = []
        for i in range(self.settings.focus_before_long_break):
            seq.append(FOCUS)
            if i < self.settings.focus_before_long_break - 1:
                seq.append(SHORT_BREAK)
        seq.append(LONG_BREAK)
        return seq

    def duration_seconds(self, kind: str | None = None) -> int:
        kind = kind or self.current_kind
        minutes = {
            FOCUS: self.settings.focus_minutes,
            SHORT_BREAK: self.settings.short_break_minutes,
            LONG_BREAK: self.settings.long_break_minutes,
        }[kind]
        return minutes * 60

    def remaining_seconds(self) -> int:
        """Segundos restantes da etapa atual (sem avançar etapas)."""
        return max(0, self.duration_seconds() - int(self._elapsed()))

    def _elapsed(self) -> float:
        if self._running and self._started_at is not None:
            return self._paused_elapsed + (self._now() - self._started_at).total_seconds()
        return self._paused_elapsed

    def start(self) -> None:
        if self._running:
            return
        self._started_at = self._now()
        self._running = True
        self.tick()

    def pause(self) -> None:
        if not self._running:
            return
        self.tick()
        if not self._running:
            return
        self._paused_elapsed = self._elapsed()
        self._running = False
        self._started_at = None

    def resume(self) -> None:
        self.start()

    def reset(self) -> None:
        """Zera o ciclo atual sem apagar o histórico."""
        self._index = 0
        self._paused_elapsed = 0.0
        self._started_at = None
        self._running = False
        self.message = ""

    def tick(self) -> None:
        """Conclui as etapas cujo tempo já passou, registra cada uma e avisa."""
        if not self._running or self._started_at is None:
            return
        while True:
            kind = self.current_kind
            duration = self.duration_seconds(kind)
            if self._elapsed() < duration:
                return
            # A próxima etapa começa quando esta deveria ter terminado, não quando o tick roda.
            ended_at = self._started_at + timedelta(seconds=duration - self._paused_elapsed)
            # O relógio avança antes do aviso: se o aviso falhar, a etapa não conta de novo.
            self._started_at = ended_at
            self._paused_elapsed = 0.0
            self._complete(kind, duration, ended_at)

    def _complete(self, kind: str, duration: int, ended_at: datetime) -> None:
        self._steps.add(kind, duration, ended_at.astimezone(UTC).isoformat())
        self._index = (self._index + 1) % len(self._sequence())
        if self._index == 0:
            self.cycle_count += 1
        self._announce_step(kind)

    def _announce_step(self, kind: str) -> None:
        phrase = ANNOUNCEMENTS[kind]
        if kind == FOCUS and self.current_kind == LONG_BREAK:
            phrase = LONG_BREAK_ANNOUNCEMENT
        try:
            self._announce(phrase)
            self.message = phrase
        except SpeechError:
            # Sem voz, o aviso fica só na tela.
            self.message = phrase

    def close(self) -> None:
        """Fechar com um ciclo em andamento para o relógio; ele não segue em segundo plano."""
        self.tick()
        self._paused_elapsed = self._elapsed()
        self._running = False
        self._started_at = None


def utc_now() -> datetime:
    return datetime.now(UTC)
