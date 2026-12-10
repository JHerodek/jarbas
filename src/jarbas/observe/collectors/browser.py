"""Coletor do navegador (fonte `navegador`): só domínios, do período observado.

Lê uma cópia do arquivo de histórico do Google Chrome, sem extensão no navegador. A cópia é
apagada logo depois. Só as visitas com horário a partir do início da sessão entram, e de cada
endereço fica só o domínio (ex.: `exemplo.com.br`): sem caminho, sem consulta e sem título.

Sem sessão ligada, o arquivo nem é copiado. Leitura do disco roda fora da thread da interface
quando chamada pela ligação dos coletores.
"""

import asyncio
import os
import shutil
import sqlite3
import tempfile
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from jarbas.observe.session import ObservationSession

SOURCE = "navegador"
# Chrome guarda horários como microssegundos desde 1601-01-01 UTC (formato WebKit).
_WEBKIT_EPOCH_OFFSET_US = 11_644_473_600 * 1_000_000


def chrome_history_path(local_app_data: str | None = None) -> Path | None:
    """Caminho padrão do histórico do Chrome no Windows, ou None fora do Windows."""
    base = local_app_data if local_app_data is not None else os.environ.get("LOCALAPPDATA")
    if not base:
        return None
    return Path(base) / "Google" / "Chrome" / "User Data" / "Default" / "History"


def _to_webkit(moment: datetime) -> int:
    return int(moment.timestamp() * 1_000_000) + _WEBKIT_EPOCH_OFFSET_US


class BrowserHistoryCollector:
    """Lê só visitas novas: guarda o último horário já gravado nesta sessão.

    A cópia e a leitura do arquivo rodam em outra thread (`asyncio.to_thread`), porque é disco.
    A gravação na sessão volta à thread da interface, que é dona da conexão SQLite.
    """

    def __init__(self, session: ObservationSession, history_file: Path, scratch_dir: Path) -> None:
        self._session = session
        self._history_file = history_file
        self._scratch_dir = scratch_dir
        self._session_started: datetime | None = None
        self._last_visit: int | None = None

    async def collect(self) -> int:
        """Grava as visitas novas desde a última leitura. Devolve quantas entraram."""
        started = self._session.started_at
        if not self._session.active or started is None:
            return 0
        if started != self._session_started:  # sessão nova: começa do início dela
            self._session_started = started
            self._last_visit = None
        if not self._history_file.is_file():
            return 0

        since = self._last_visit if self._last_visit is not None else _to_webkit(started)
        visits = await asyncio.to_thread(_read_visits, self._history_file, self._scratch_dir, since)
        recorded = 0
        for visit_time, host in visits:
            self._last_visit = (
                visit_time if self._last_visit is None else max(self._last_visit, visit_time)
            )
            if self._session.record(SOURCE, "visita", {"dominio": host}):
                recorded += 1
        return recorded


def _read_visits(history_file: Path, scratch_dir: Path, since: int) -> list[tuple[int, str]]:
    """Trabalho de disco: copia o histórico e lê as visitas depois de `since`. Roda em thread."""
    scratch_dir.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix="history-", dir=scratch_dir)
    os.close(fd)
    copy = Path(name)
    try:
        shutil.copy2(history_file, copy)
        return _visits_after(copy, since)
    finally:
        copy.unlink(missing_ok=True)


def _visits_after(history_copy: Path, since_webkit: int) -> list[tuple[int, str]]:
    uri = history_copy.as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        rows = conn.execute(
            "SELECT visits.visit_time, urls.url FROM visits JOIN urls ON urls.id = visits.url "
            "WHERE visits.visit_time > ? ORDER BY visits.visit_time",
            (since_webkit,),
        ).fetchall()
    finally:
        conn.close()
    visits: list[tuple[int, str]] = []
    for visit_time, url in rows:
        host = urlsplit(str(url)).hostname
        if host:
            visits.append((int(visit_time), host.lower()))
    return visits
