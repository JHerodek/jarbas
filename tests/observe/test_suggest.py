import asyncio
import json
import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from jarbas.automations.model import (
    AutomationError,
    AutomationRepository,
    EngineStep,
    WeeklySchedule,
)
from jarbas.engines.base import Done, TextDelta
from jarbas.engines.fake import FakeEngine
from jarbas.observe.aggregate import summarize
from jarbas.observe.session import ObservationSession
from jarbas.observe.suggest import SUGGEST_INSTRUCTION, draft_from_suggestion, suggest
from jarbas.storage.db import Database
from jarbas.storage.observe_repository import ObserveRepository, StoredEvent

BASE = datetime(2026, 12, 7, 8, 0, tzinfo=UTC)
SUGGESTION = "Relatório semanal de contas no Chrome\nAbra o banco toda segunda."


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    db = Database(tmp_path / "dados" / "jarbas.sqlite3")
    connection = db.connect()
    db.upgrade(connection)
    yield connection
    connection.close()


def _events() -> list[StoredEvent]:
    return [
        StoredEvent(
            source="apps",
            kind="janela",
            occurred_at=BASE + timedelta(minutes=i),
            duration_s=60.0,
            detail={"processo": "chrome.exe", "titulo": "Extrato - https://bank.example.com/x"},
        )
        for i in range(3)
    ] + [
        StoredEvent(
            source="navegador",
            kind="visita",
            occurred_at=BASE + timedelta(minutes=5),
            duration_s=None,
            detail={"dominio": "bank.example.com"},
        )
    ]


# AC008: o motor recebe só o resumo agregado, sem ferramentas.
def test_engine_receives_only_the_aggregated_summary() -> None:
    summary = summarize(_events())
    engine = FakeEngine(script=[[TextDelta(SUGGESTION), Done()]])

    answer = asyncio.run(suggest(engine, summary))

    assert answer == SUGGESTION
    assert len(engine.calls) == 1
    (message,) = engine.calls[0]
    expected = (
        f"{SUGGEST_INSTRUCTION}\n\nResumo:\n"
        f"{json.dumps(summary, ensure_ascii=False, sort_keys=True)}"
    )
    assert message.content == expected
    assert "Extrato" not in message.content
    assert "https://" not in message.content


# AC008: o rascunho nasce desativado e sem aprovação.
def test_draft_is_created_disabled_and_not_approved(conn: sqlite3.Connection) -> None:
    repo = AutomationRepository(conn)

    draft = draft_from_suggestion(repo, SUGGESTION)

    stored = repo.get(draft.id)
    assert stored is not None
    assert stored.active is False
    assert stored.approved is False
    assert stored.name == "Relatório semanal de contas no Chrome"
    assert stored.steps == (EngineStep(prompt=SUGGESTION),)
    assert stored.schedule == WeeklySchedule(weekdays=(1,), times=("08:00",))


def test_draft_name_is_limited_and_falls_back_when_empty(conn: sqlite3.Connection) -> None:
    repo = AutomationRepository(conn)

    long_draft = draft_from_suggestion(repo, "x" * 200)
    punctuation_draft = draft_from_suggestion(repo, "-- \nDetalhe da sugestão")

    assert len(long_draft.name) == 60
    assert punctuation_draft.name == "Automação sugerida"


def test_blank_suggestion_is_refused(conn: sqlite3.Connection) -> None:
    with pytest.raises(AutomationError):
        draft_from_suggestion(AutomationRepository(conn), "   ")


def test_observation_store_feeds_the_summary(conn: sqlite3.Connection) -> None:
    repo = ObserveRepository(conn)
    session = ObservationSession(repo, clock=lambda: BASE)
    session.start(frozenset({"navegador"}))
    session.record("navegador", "visita", {"dominio": "bank.example.com"})

    summary = summarize(repo.events())

    assert summary["frequencia"]["dominios"] == {"bank.example.com": 1}
