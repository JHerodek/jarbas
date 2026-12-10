"""Laço da observação: liga os coletores escolhidos e os roda só com a sessão ligada.

Intervalos da spec: janela ativa a cada 2 s, arquivos (drain) a cada 5 s, navegador a cada
5 min e também ao desligar. Ao desligar, `flush_and_end` grava o que falta e só então a sessão
fecha, porque depois de fechar a sessão a gravação já é recusada.

Pasta que sumiu ou saiu das permitidas: o coletor dela para, a tela recebe um aviso
(`pop_notices`), e as outras fontes seguem. A leitura do disco do navegador roda fora da thread
da interface dentro do próprio coletor.
"""

import asyncio
import time
from collections.abc import Callable
from pathlib import Path

from jarbas.observe.collectors.browser import BrowserHistoryCollector
from jarbas.observe.collectors.files import FilesCollector
from jarbas.observe.collectors.windows_activity import (
    ActiveWindowSource,
    WindowActivityCollector,
    WindowSample,
)
from jarbas.observe.session import ObservationSession

WINDOW_SECONDS = 2.0
FILES_SECONDS = 5.0
BROWSER_SECONDS = 300.0


class NoForegroundSource:
    """Usado fora do Windows: não há janela para amostrar, então nada é gravado."""

    def sample(self) -> WindowSample | None:
        return None


def _inside(folder: Path, allowed: list[Path]) -> bool:
    return any(folder.is_relative_to(base) for base in allowed)


class ObservationRunner:
    def __init__(
        self,
        session: ObservationSession,
        window_source: ActiveWindowSource,
        allowed_folders: list[Path],
        browser: BrowserHistoryCollector | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._session = session
        self._window_source = window_source
        self._allowed = [p.resolve() for p in allowed_folders]
        self._browser = browser
        self._clock = clock
        self._windows: WindowActivityCollector | None = None
        self._files: FilesCollector | None = None
        self._due: dict[str, float] = {}
        self._notices: list[str] = []

    @property
    def allowed_folders(self) -> list[Path]:
        return list(self._allowed)

    def pop_notices(self) -> list[str]:
        """Avisos para a tela (ex.: pasta que deixou de ser observada). Esvazia a lista."""
        notices, self._notices = self._notices, []
        return notices

    def begin(self) -> None:
        """Começa a coleta das fontes da sessão recém-ligada."""
        now = self._clock()
        sources = self._session.sources
        if "apps" in sources:
            self._windows = WindowActivityCollector(
                self._session, self._window_source, clock=self._clock
            )
            self._due["apps"] = now
        if "arquivos" in sources:
            folders = self._usable_folders(self._session.folders)
            self._files = FilesCollector(self._session, folders, self._allowed)
            self._files.start_watching()
            self._due["arquivos"] = now + FILES_SECONDS
        if "navegador" in sources and self._browser is not None:
            self._due["navegador"] = now

    def _usable_folders(self, folders: tuple[Path, ...]) -> list[Path]:
        usable: list[Path] = []
        for folder in folders:
            resolved = folder.resolve()
            if not resolved.is_dir():
                self._notices.append(
                    f"A pasta {folder.name} não existe mais e parou de ser observada."
                )
            elif not _inside(resolved, self._allowed):
                self._notices.append(
                    f"A pasta {folder.name} saiu das pastas permitidas e parou de ser observada."
                )
            else:
                usable.append(resolved)
        return usable

    async def tick(self) -> None:
        """Um passo do laço: roda o que está vencido, e nada se a sessão estiver desligada."""
        if not self._session.active:
            return
        now = self._clock()
        if self._windows is not None and now >= self._due.get("apps", now):
            self._windows.sample()
            self._due["apps"] = now + WINDOW_SECONDS
        if self._files is not None and now >= self._due.get("arquivos", now):
            self._check_folders()
            if self._files is not None:
                self._files.drain()
            self._due["arquivos"] = now + FILES_SECONDS
        browser_due = self._due.get("navegador", now)
        if (
            self._browser is not None
            and "navegador" in self._session.sources
            and now >= browser_due
        ):
            await self._browser.collect()
            self._due["navegador"] = now + BROWSER_SECONDS

    def _check_folders(self) -> None:
        if self._files is None:
            return
        current = self._files.folders
        usable = self._usable_folders(tuple(current))
        if len(usable) == len(current):
            return
        if usable:
            # Solta só as pastas que saíram: recriar o watchdog perderia eventos das outras.
            self._files.drop_folders([f for f in current if f not in usable])
            return
        self._files.drain()
        self._files.stop_watching()
        self._files = None

    async def run(self, stop: asyncio.Event, step: float = 1.0) -> None:
        """Laço assíncrono da interface: chama `tick` a cada `step` segundos até `stop`."""
        while not stop.is_set():
            await self.tick()
            await asyncio.sleep(step)

    async def flush_and_end(self) -> None:
        """Ao desligar: grava o que falta (ainda com a sessão ligada) e para os coletores."""
        if self._windows is not None:
            self._windows.finish()
        if self._files is not None:
            self._files.drain()
            self._files.stop_watching()
        if self._browser is not None and "navegador" in self._session.sources:
            await self._browser.collect()
        self._reset()

    def finish_now(self) -> None:
        """Ao fechar o app: grava janela e arquivos pendentes sem esperar o navegador.

        O loop asyncio já está parando, então a leitura do histórico do navegador (em outra
        thread) fica para a próxima sessão.
        """
        if self._windows is not None:
            self._windows.finish()
        if self._files is not None:
            self._files.drain()
            self._files.stop_watching()
        self._reset()

    def abort(self) -> None:
        """Para tudo sem gravar mais nada (usado por "apagar tudo")."""
        if self._files is not None:
            self._files.stop_watching()
        self._reset()

    def _reset(self) -> None:
        self._windows = None
        self._files = None
        self._due.clear()
