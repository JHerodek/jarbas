"""Terminal embutido do painel (specs/widgets/terminal/spec.md).

Shell: PowerShell (decisão de F5-T07). Só o teclado do usuário escreve nele: o método
`send` é chamado pela tela, e este módulo não é importado por ferramentas do registro,
pelos motores nem pela voz. A saída fica só na tela (`lines`); nada vai ao motor.
"""

import subprocess
import threading
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Protocol

from jarbas.widgets.base import Widget

SHELL_COMMAND = ["powershell.exe", "-NoLogo", "-NoProfile", "-Command", "-"]
OUTPUT_LIMIT = 500
CLOSED = "Terminal fechado. Feche e abra o widget de novo para outro terminal."


class TerminalError(RuntimeError):
    """Terminal fechado ou indisponível. A mensagem já está em pt-BR."""


class ShellSession(Protocol):
    def write(self, text: str) -> None: ...

    def read_lines(self) -> Iterable[str]: ...

    def close(self) -> None: ...


class PowerShellSession:
    """Processo do PowerShell com entrada e saída por pipes. Só funciona no Windows."""

    def __init__(self, cwd: Path) -> None:
        self._process = subprocess.Popen(
            SHELL_COMMAND,
            cwd=cwd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )

    @property
    def running(self) -> bool:
        return self._process.poll() is None

    def write(self, text: str) -> None:
        if self._process.stdin is None or not self.running:
            raise TerminalError(CLOSED)
        try:
            self._process.stdin.write(text + "\n")
            self._process.stdin.flush()
        except OSError:  # o shell saiu (ex.: `exit`) entre a checagem e a escrita
            raise TerminalError(CLOSED) from None

    def read_lines(self) -> Iterable[str]:
        if self._process.stdout is None:
            return
        yield from iter(self._process.stdout.readline, "")

    def close(self) -> None:
        if self._process.poll() is None:
            self._process.terminate()
            try:
                self._process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self._process.kill()


class TerminalWidget(Widget):
    widget_id = "terminal"
    title = "Terminal"
    width = 420
    height = 300

    def __init__(
        self,
        allowed_folders: Sequence[Path],
        start_session: Callable[[Path], ShellSession] = PowerShellSession,
    ) -> None:
        self._roots = tuple(folder.resolve() for folder in allowed_folders)
        self._start = start_session
        self._session: ShellSession | None = None
        self._reader: threading.Thread | None = None
        self._lock = threading.Lock()
        self._lines: list[str] = []

    @property
    def lines(self) -> list[str]:
        with self._lock:
            return list(self._lines[-OUTPUT_LIMIT:])

    def open(self) -> None:
        if self._session is not None:
            return
        cwd = self._roots[0] if self._roots else Path.home()
        session = self._start(cwd)
        self._session = session
        self._reader = threading.Thread(target=self._read, args=(session,), daemon=True)
        self._reader.start()

    def send(self, text: str) -> None:
        """Envia o que o usuário digitou no widget. Não há outro caminho de escrita."""
        if self._session is None:
            raise TerminalError(CLOSED)
        try:
            self._session.write(text)
        except TerminalError:
            # O shell morreu: solta a sessão para o próximo `open` começar uma nova.
            self.close()
            raise

    def close(self) -> None:
        session, self._session = self._session, None
        if session is not None:
            session.close()
        if self._reader is not None:
            self._reader.join(timeout=2)
            self._reader = None

    def _read(self, session: ShellSession) -> None:
        for line in session.read_lines():
            with self._lock:
                self._lines.append(line.rstrip("\r\n"))
                del self._lines[:-OUTPUT_LIMIT]
