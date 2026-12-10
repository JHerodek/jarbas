import asyncio
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from jarbas.observe.collectors.browser import (
    _WEBKIT_EPOCH_OFFSET_US,
    BrowserHistoryCollector,
    chrome_history_path,
)
from jarbas.observe.session import ObservationSession
from jarbas.storage.db import Database
from jarbas.storage.observe_repository import ObserveRepository

START = datetime(2026, 12, 10, 8, 0, tzinfo=UTC)


def _webkit(moment: datetime) -> int:
    return int(moment.timestamp() * 1_000_000) + _WEBKIT_EPOCH_OFFSET_US


def _make_history(path: Path, visits: list[tuple[str, datetime]]) -> None:
    """Histórico sintético no formato do Chrome: tabelas `urls` e `visits`."""
    path.unlink(missing_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE urls (id INTEGER PRIMARY KEY, url TEXT, title TEXT)")
    conn.execute("CREATE TABLE visits (id INTEGER PRIMARY KEY, url INTEGER, visit_time INTEGER)")
    for index, (url, when) in enumerate(visits, start=1):
        conn.execute("INSERT INTO urls (id, url, title) VALUES (?, ?, ?)", (index, url, "Título"))
        conn.execute("INSERT INTO visits (url, visit_time) VALUES (?, ?)", (index, _webkit(when)))
    conn.commit()
    conn.close()


@pytest.fixture
def conn(tmp_path: Path) -> sqlite3.Connection:
    db = Database(tmp_path / "dados" / "jarbas.sqlite3")
    connection = db.connect()
    db.upgrade(connection)
    yield connection
    connection.close()


# AC006: só domínios do período observado.
def test_only_domains_from_the_observed_period_are_recorded(
    tmp_path: Path, conn: sqlite3.Connection
) -> None:
    history = tmp_path / "History"
    _make_history(
        history,
        [
            ("https://antes.example.com/velho?x=1", START - timedelta(hours=2)),
            ("https://www.exemplo.com.br/busca?q=segredo", START + timedelta(minutes=5)),
            ("https://docs.python.org/3/library/sqlite3.html#title", START + timedelta(minutes=9)),
        ],
    )
    session = ObservationSession(ObserveRepository(conn), clock=lambda: START)
    session.start(frozenset({"navegador"}))
    collector = BrowserHistoryCollector(session, history, tmp_path / "scratch")

    assert asyncio.run(collector.collect()) == 2

    rows = conn.execute("SELECT detail FROM observe_events ORDER BY id").fetchall()
    details = [str(r[0]) for r in rows]
    assert details == [
        '{"dominio": "www.exemplo.com.br"}',
        '{"dominio": "docs.python.org"}',
    ]
    joined = " ".join(details)
    assert "segredo" not in joined and "/busca" not in joined and "Título" not in joined


def test_nothing_is_read_while_session_is_off(tmp_path: Path, conn: sqlite3.Connection) -> None:
    history = tmp_path / "History"
    _make_history(history, [("https://exemplo.com.br/", START)])
    session = ObservationSession(ObserveRepository(conn))
    collector = BrowserHistoryCollector(session, history, tmp_path / "scratch")

    assert asyncio.run(collector.collect()) == 0
    assert not (tmp_path / "scratch").exists()


def test_copy_is_removed_after_reading(tmp_path: Path, conn: sqlite3.Connection) -> None:
    history = tmp_path / "History"
    _make_history(history, [("https://exemplo.com.br/", START + timedelta(minutes=1))])
    session = ObservationSession(ObserveRepository(conn), clock=lambda: START)
    session.start(frozenset({"navegador"}))
    scratch = tmp_path / "scratch"

    asyncio.run(BrowserHistoryCollector(session, history, scratch).collect())

    assert list(scratch.iterdir()) == []


def test_missing_history_file_records_nothing(tmp_path: Path, conn: sqlite3.Connection) -> None:
    session = ObservationSession(ObserveRepository(conn))
    session.start(frozenset({"navegador"}))

    collector = BrowserHistoryCollector(session, tmp_path / "nao-existe", tmp_path / "scratch")

    assert asyncio.run(collector.collect()) == 0


def test_chrome_path_comes_from_local_app_data() -> None:
    path = chrome_history_path(local_app_data="C:/Users/x/AppData/Local")

    assert path == (
        Path("C:/Users/x/AppData/Local") / "Google" / "Chrome" / "User Data" / "Default" / "History"
    )
    assert chrome_history_path(local_app_data="") is None


def test_second_read_does_not_duplicate_visits(tmp_path: Path, conn: sqlite3.Connection) -> None:
    history = tmp_path / "History"
    _make_history(history, [("https://a.example.com/", START + timedelta(minutes=1))])
    session = ObservationSession(ObserveRepository(conn), clock=lambda: START)
    session.start(frozenset({"navegador"}))
    collector = BrowserHistoryCollector(session, history, tmp_path / "scratch")

    assert asyncio.run(collector.collect()) == 1
    assert asyncio.run(collector.collect()) == 0

    # visita nova depois da primeira leitura entra, e só ela
    _make_history(
        history,
        [
            ("https://a.example.com/", START + timedelta(minutes=1)),
            ("https://b.example.org/", START + timedelta(minutes=2)),
        ],
    )
    assert asyncio.run(collector.collect()) == 1
    assert conn.execute("SELECT COUNT(*) FROM observe_events").fetchone()[0] == 2


def test_history_is_read_outside_the_ui_thread(
    tmp_path: Path, conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    import threading

    import jarbas.observe.collectors.browser as browser_module

    history = tmp_path / "History"
    _make_history(history, [("https://exemplo.com.br/", START + timedelta(minutes=1))])
    session = ObservationSession(ObserveRepository(conn), clock=lambda: START)
    session.start(frozenset({"navegador"}))
    ui_thread = threading.current_thread()
    seen: list[threading.Thread] = []
    original = browser_module._visits_after

    def spy(path: Path, since: int) -> list[tuple[int, str]]:
        seen.append(threading.current_thread())
        return original(path, since)

    monkeypatch.setattr(browser_module, "_visits_after", spy)

    asyncio.run(BrowserHistoryCollector(session, history, tmp_path / "scratch").collect())

    assert seen and seen[0] is not ui_thread
