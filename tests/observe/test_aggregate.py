import json
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

from jarbas.observe.aggregate import summarize
from jarbas.observe.session import ObservationSession
from jarbas.storage.db import Database
from jarbas.storage.observe_repository import ObserveRepository, StoredEvent

BASE = datetime(2026, 12, 7, 8, 0, tzinfo=UTC)


def _event(
    source: str,
    kind: str,
    minutes: int,
    detail: dict[str, object],
    duration: float | None = None,
) -> StoredEvent:
    return StoredEvent(
        source=source,
        kind=kind,
        occurred_at=BASE + timedelta(minutes=minutes),
        duration_s=duration,
        detail=detail,
    )


def _routine() -> list[StoredEvent]:
    """Três dias de uma rotina: abrir o Bloco de Notas e depois o Chrome, em pastas e sites."""
    events: list[StoredEvent] = []
    for day in range(3):
        offset = day * 24 * 60
        events += [
            _event(
                "apps",
                "janela",
                offset,
                {"processo": "notepad.exe", "titulo": "Segredo: contrato-2026.docx - Bloco"},
                duration=600,
            ),
            _event(
                "apps",
                "janela",
                offset + 10,
                {"processo": "chrome.exe", "titulo": "Banco - https://bank.example.com/conta"},
                duration=300,
            ),
            _event("navegador", "visita", offset + 11, {"dominio": "bank.example.com"}),
        ]
    events.append(_event("arquivos", "arquivo", 500, {"operacao": "criado", "pasta": "trabalho"}))
    return events


# AC007: os padrões aparecem e o resumo não tem títulos, caminhos completos nem URLs completas.
def test_repeated_sequences_and_frequencies_are_found() -> None:
    summary = summarize(_routine())

    sequences = {
        tuple(item["sequencia"]): item["vezes"] for item in summary["sequencias_repetidas"]
    }
    assert sequences[("app:notepad.exe", "app:chrome.exe")] == 3
    assert summary["frequencia"]["apps"] == {"notepad.exe": 3, "chrome.exe": 3}
    assert summary["frequencia"]["dominios"] == {"bank.example.com": 3}
    assert summary["frequencia"]["pastas"] == {"trabalho": 1}
    assert summary["tempo_por_app_s"] == {"notepad.exe": 1800, "chrome.exe": 900}


def test_summary_never_contains_titles_paths_or_full_urls() -> None:
    events = _routine() + [
        _event(
            "arquivos",
            "arquivo",
            6,
            {"operacao": "aberto", "pasta": "C:\\Users\\joao\\Documents\\clientes"},
        ),
    ]

    dumped = json.dumps(summarize(events), ensure_ascii=False)

    assert "Segredo" not in dumped
    assert "contrato" not in dumped
    assert "joao" not in dumped and "Users" not in dumped
    assert "https://" not in dumped and "/conta" not in dumped
    assert "Banco" not in dumped
    assert "clientes" in dumped  # só o nome da pasta observada


def test_hours_are_counted_in_local_time() -> None:
    summary = summarize(_routine())

    expected_hour = str(BASE.astimezone().hour)
    assert summary["horarios"][expected_hour] == 9


def test_invalid_domains_and_empty_names_are_dropped() -> None:
    events = [
        _event("navegador", "visita", 0, {"dominio": "http://exemplo.com/caminho"}),
        _event("navegador", "visita", 1, {"dominio": "sem-ponto"}),
        _event("apps", "janela", 2, {"processo": "", "titulo": "x"}),
    ]

    summary = summarize(events)

    assert summary["eventos"] == 0
    assert summary["frequencia"]["dominios"] == {}


def test_no_events_gives_empty_summary() -> None:
    summary = summarize([])

    assert summary["periodo"] is None
    assert summary["eventos"] == 0
    assert summary["sequencias_repetidas"] == []


def test_events_read_back_from_repository_feed_the_summary(tmp_path: Path) -> None:
    db = Database(tmp_path / "dados" / "jarbas.sqlite3")
    conn: sqlite3.Connection = db.connect()
    db.upgrade(conn)
    clock_now = [BASE]

    def clock() -> datetime:
        clock_now[0] += timedelta(minutes=1)
        return clock_now[0]

    repo = ObserveRepository(conn)
    session = ObservationSession(repo, clock=clock)
    session.start(frozenset({"apps", "navegador"}))
    session.record("apps", "janela", {"processo": "notepad.exe", "titulo": "t"}, 60.0)
    session.record("navegador", "visita", {"dominio": "exemplo.com.br"})

    stored = repo.events()

    assert [e.source for e in stored] == ["apps", "navegador"]
    assert summarize(stored)["frequencia"]["dominios"] == {"exemplo.com.br": 1}
    assert repo.events(since=BASE + timedelta(hours=1)) == []
    conn.close()
