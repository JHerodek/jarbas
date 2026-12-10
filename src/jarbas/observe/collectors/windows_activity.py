"""Coletor de apps e janelas (fonte `apps`): processo e título da janela em primeiro plano.

Uma amostra da janela ativa vira um evento quando a janela muda; o evento leva a duração do
trecho em que ela ficou em primeiro plano. O título fica só no SQLite local: o agregador
(F7-T07) e o motor nunca o recebem.

A leitura real usa a API do Windows por `ctypes` e só funciona no Windows. Os testes usam uma
fonte simulada que implementa `ActiveWindowSource`.
"""

import ntpath
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from jarbas.observe.session import ObservationSession

SOURCE = "apps"
_MAX_PATH = 32768
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


@dataclass(frozen=True)
class WindowSample:
    process: str  # nome do executável, ex.: "notepad.exe"
    title: str


class ActiveWindowSource(Protocol):
    def sample(self) -> WindowSample | None: ...


class WindowsForegroundSource:
    """Lê a janela em primeiro plano pela API do Windows. Só roda no Windows."""

    def sample(self) -> WindowSample | None:
        if sys.platform != "win32":
            raise OSError("a leitura de janelas só existe no Windows")
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None
        length = user32.GetWindowTextLengthW(hwnd)
        title = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, title, length + 1)
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        process_name = ""
        handle = kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
        if handle:
            try:
                size = wintypes.DWORD(_MAX_PATH)
                path = ctypes.create_unicode_buffer(_MAX_PATH)
                if kernel32.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(size)):
                    process_name = ntpath.basename(path.value)
            finally:
                kernel32.CloseHandle(handle)
        return WindowSample(process=process_name, title=title.value)


class WindowActivityCollector:
    def __init__(
        self,
        session: ObservationSession,
        source: ActiveWindowSource,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._session = session
        self._source = source
        self._clock = clock
        self._current: WindowSample | None = None
        self._since = 0.0

    def sample(self) -> None:
        """Olha a janela ativa agora. Se mudou, fecha o trecho anterior com a duração."""
        now = self._clock()
        current = self._source.sample()
        if current == self._current:
            return
        self._emit(now)
        self._current = current
        self._since = now

    def finish(self) -> None:
        """Fecha o trecho em curso (ex.: ao desligar a observação)."""
        self._emit(self._clock())
        self._current = None

    def _emit(self, now: float) -> None:
        if self._current is None:
            return
        duration = now - self._since
        if duration <= 0:
            return
        self._session.record(
            SOURCE,
            "janela",
            {"processo": self._current.process, "titulo": self._current.title},
            duration_s=round(duration, 1),
        )
