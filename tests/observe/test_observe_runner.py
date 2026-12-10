import asyncio
import shutil
import sqlite3
import time
from collections.abc import Awaitable, Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from jarbas.observe.collectors.browser import BrowserHistoryCollector
from jarbas.observe.collectors.windows_activity import WindowSample
from jarbas.observe.runner import ObservationRunner
from jarbas.observe.session import ObservationSession
from jarbas.storage.db import Database
from jarbas.storage.observe_repository import ObserveRepository

START = datetime(2026, 12, 10, 8, 0, tzinfo=UTC)
_WEBKIT_EPOCH_OFFSET_US = 11_644_473_600 * 1_000_000


def _make_history(path: Path, visits: list[tuple[str, datetime]]) -> None:
    """Histórico sintético no formato do Chrome: tabelas `urls` e `visits`."""
    path.unlink(missing_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE urls (id INTEGER PRIMARY KEY, url TEXT, title TEXT)")
    conn.execute("CREATE TABLE visits (id INTEGER PRIMARY KEY, url INTEGER, visit_time INTEGER)")
    for index, (url, when) in enumerate(visits, start=1):
        webkit = int(when.timestamp() * 1_000_000) + _WEBKIT_EPOCH_OFFSET_US
        conn.execute("INSERT INTO urls (id, url, title) VALUES (?, ?, ?)", (index, url, "T"))
        conn.execute("INSERT INTO visits (url, visit_time) VALUES (?, ?)", (index, webkit))
    conn.commit()
    conn.close()


NOTEPAD = WindowSample(process="notepad.exe", title="Sem título")


class FakeWindows:
    def sample(self) -> WindowSample | None:
        return NOTEPAD


class Clock:
    """Relógio do laço, avançado pelo teste (segundos, como `time.monotonic`)."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    db = Database(tmp_path / "dados" / "jarbas.sqlite3")
    connection = db.connect()
    db.upgrade(connection)
    yield connection
    connection.close()


def _rows(conn: sqlite3.Connection) -> list[tuple[str, str]]:
    rows = conn.execute("SELECT source, kind FROM observe_events ORDER BY id").fetchall()
    return [(str(s), str(k)) for s, k in rows]


def _wait_for(step: Callable[[], Awaitable[None]], done: Callable[[], bool]) -> None:
    """Roda `step` até `done` ficar verdadeiro (o watchdog entrega eventos em outra thread)."""

    async def loop() -> None:
        deadline = time.monotonic() + 5.0
        while not done():
            if time.monotonic() > deadline:
                raise AssertionError("o laço não gravou a tempo")
            await step()
            await asyncio.sleep(0.05)

    asyncio.run(loop())


def _runner(
    session: ObservationSession,
    clock: Clock,
    folders: list[Path],
    browser: BrowserHistoryCollector | None = None,
) -> ObservationRunner:
    return ObservationRunner(
        session,
        FakeWindows(),
        allowed_folders=folders,
        browser=browser,
        clock=clock,
    )


# AC002/AC004: cada fonte ligada gera eventos; a sessão não grava nada sem ligar.
def test_each_source_records_while_on(tmp_path: Path, conn: sqlite3.Connection) -> None:
    work = tmp_path / "trabalho"
    work.mkdir()
    history = tmp_path / "History"
    _make_history(history, [("https://exemplo.com.br/x", START + timedelta(minutes=1))])
    session = ObservationSession(ObserveRepository(conn), clock=lambda: START)
    clock = Clock()
    browser = BrowserHistoryCollector(session, history, tmp_path / "scratch")
    runner = _runner(session, clock, [tmp_path], browser=browser)
    session.start(frozenset({"apps", "arquivos", "navegador"}), (work,))
    runner.begin()
    try:
        clock.now += 2
        asyncio.run(runner.tick())
        (work / "nota.txt").write_text("x", encoding="utf-8")

        async def step() -> None:
            clock.now += 10
            await runner.tick()

        _wait_for(step, lambda: any(s == "arquivos" for s, _ in _rows(conn)))
        asyncio.run(runner.flush_and_end())
    finally:
        session.stop()

    sources = {source for source, _ in _rows(conn)}
    assert {"apps", "arquivos", "navegador"} <= sources


def test_nothing_is_recorded_while_session_is_off(tmp_path: Path, conn: sqlite3.Connection) -> None:
    session = ObservationSession(ObserveRepository(conn))
    clock = Clock()
    runner = _runner(session, clock, [tmp_path])

    for _ in range(3):
        clock.now += 10
        asyncio.run(runner.tick())

    assert _rows(conn) == []


# AC002: ao desligar, a última janela é gravada antes de a sessão fechar.
def test_stop_flushes_open_window_before_closing(tmp_path: Path, conn: sqlite3.Connection) -> None:
    session = ObservationSession(ObserveRepository(conn))
    clock = Clock()
    runner = _runner(session, clock, [tmp_path])
    session.start(frozenset({"apps"}))
    runner.begin()
    asyncio.run(runner.tick())
    clock.now += 30

    asyncio.run(runner.flush_and_end())
    session.stop()

    assert _rows(conn) == [("apps", "janela")]
    assert session.record("apps", "janela", {"processo": "x"}) is False


# Casos de borda da spec: pasta que sumiu para e avisa; as outras fontes seguem.
def test_removed_folder_stops_alone_and_notifies(tmp_path: Path, conn: sqlite3.Connection) -> None:
    gone = tmp_path / "sumiu"
    kept = tmp_path / "ficou"
    gone.mkdir()
    kept.mkdir()
    session = ObservationSession(ObserveRepository(conn))
    clock = Clock()
    runner = _runner(session, clock, [tmp_path])
    session.start(frozenset({"apps", "arquivos"}), (gone, kept))
    runner.begin()
    try:
        shutil.rmtree(gone)
        (kept / "arquivo.md").write_text("x", encoding="utf-8")

        async def step() -> None:
            clock.now += 10
            await runner.tick()

        _wait_for(step, lambda: any(s == "arquivos" for s, _ in _rows(conn)))
        notices = runner.pop_notices()
        clock.now += 30
        asyncio.run(runner.flush_and_end())
    finally:
        session.stop()

    assert any("sumiu" in notice and "parou" in notice for notice in notices)
    assert any(source == "apps" for source, _ in _rows(conn))
    assert runner.pop_notices() == []


def test_folder_outside_allowed_list_is_not_watched(
    tmp_path: Path, conn: sqlite3.Connection
) -> None:
    allowed = tmp_path / "permitida"
    forbidden = tmp_path / "proibida"
    allowed.mkdir()
    forbidden.mkdir()
    session = ObservationSession(ObserveRepository(conn))
    clock = Clock()
    runner = _runner(session, clock, [allowed])
    session.start(frozenset({"arquivos"}), (forbidden,))
    runner.begin()
    try:
        (forbidden / "x.txt").write_text("x", encoding="utf-8")
        time.sleep(0.5)
        clock.now += 10
        asyncio.run(runner.tick())
        notices = runner.pop_notices()
    finally:
        asyncio.run(runner.flush_and_end())
        session.stop()

    assert _rows(conn) == []
    assert any("permitidas" in notice for notice in notices)


# AC: apagar tudo para a coleta sem gravar nada mais.
def test_abort_stops_collecting_without_writing(tmp_path: Path, conn: sqlite3.Connection) -> None:
    session = ObservationSession(ObserveRepository(conn))
    clock = Clock()
    runner = _runner(session, clock, [tmp_path])
    session.start(frozenset({"apps"}))
    runner.begin()
    asyncio.run(runner.tick())
    clock.now += 30

    runner.abort()

    assert _rows(conn) == []
    session.stop()


def test_run_loop_ticks_until_stopped(tmp_path: Path, conn: sqlite3.Connection) -> None:
    session = ObservationSession(ObserveRepository(conn))
    clock = Clock()
    runner = _runner(session, clock, [tmp_path])
    session.start(frozenset({"apps"}))
    runner.begin()

    async def scenario() -> None:
        stop = asyncio.Event()
        task = asyncio.ensure_future(runner.run(stop, step=0.01))
        await asyncio.sleep(0.05)
        clock.now += 30
        await asyncio.sleep(0.05)
        stop.set()
        await task

    asyncio.run(scenario())
    asyncio.run(runner.flush_and_end())
    session.stop()

    assert _rows(conn) == [("apps", "janela")]
