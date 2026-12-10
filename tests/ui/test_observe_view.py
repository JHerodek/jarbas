import asyncio
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import QMetaObject, QObject, Qt, QUrl
from PySide6.QtQml import QQmlApplicationEngine

from jarbas.automations.model import AutomationRepository
from jarbas.engines.base import Done, TextDelta
from jarbas.engines.fake import FakeEngine
from jarbas.observe.collectors.jarbas_history import JarbasHistoryCollector
from jarbas.observe.session import ObservationSession
from jarbas.storage.db import Database
from jarbas.storage.observe_repository import ObserveRepository
from jarbas.ui.chat import ChatController
from jarbas.ui.observe_view import (
    ALREADY_ON_REPLY,
    NO_DATA_REPLY,
    NO_SUGGESTION_REPLY,
    STARTED_REPLY,
    ObserveController,
)

QML_MAIN = Path(__file__).resolve().parents[2] / "src" / "jarbas" / "ui" / "qml" / "Main.qml"


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[Any]:
    db = Database(tmp_path / "jarbas.sqlite3")
    connection = db.connect()
    db.upgrade(connection)
    yield connection
    connection.close()


def _controller(conn: Any) -> ObserveController:
    repo = ObserveRepository(conn)
    return ObserveController(ObservationSession(repo), repo)


def test_start_with_chosen_sources_then_stop_by_text(qapp: Any, conn: Any) -> None:
    controller = _controller(conn)

    controller.startWith(["historico"], [])
    assert controller.property("active") is True
    assert str(controller.property("indicator")).startswith("Observação ligada")

    asyncio.run(controller.handle_text("pare de observar"))
    assert controller.property("active") is False
    assert controller.property("indicator") == "Observação desligada"


def test_text_command_starts_and_answers_without_engine(qapp: Any, conn: Any) -> None:
    controller = _controller(conn)

    assert asyncio.run(controller.handle_text("observe minha semana")) == STARTED_REPLY
    assert asyncio.run(controller.handle_text("observe minha semana")) == ALREADY_ON_REPLY
    assert controller.property("active") is True


def test_other_text_is_not_handled(qapp: Any, conn: Any) -> None:
    controller = _controller(conn)

    assert asyncio.run(controller.handle_text("que horas são")) is None
    assert controller.property("active") is False


def test_observe_command_in_chat_never_reaches_engine(qapp: Any, conn: Any) -> None:
    controller = _controller(conn)
    engine = FakeEngine(script=[[TextDelta("não deveria"), Done()]])
    chat = ChatController(engine, observe=controller.handle_text)

    asyncio.run(chat.submit("observe minha semana"))

    assert engine.calls == []
    assert controller.property("active") is True
    assert [m["role"] for m in chat.messages] == ["user", "assistant"]
    assert chat.messages[-1]["content"] == STARTED_REPLY


def test_clear_all_stops_and_empties_store(qapp: Any, conn: Any) -> None:
    controller = _controller(conn)
    controller.toggle()
    conn.execute(
        "INSERT INTO observe_events (session_id, source, kind, occurred_at, detail) "
        "VALUES (1, 'historico', 'comando', '2026-12-10T08:00:00+00:00', '{}')"
    )

    controller.clearAll()

    assert controller.property("active") is False
    assert conn.execute("SELECT COUNT(*) FROM observe_events").fetchone()[0] == 0


def test_screen_button_opens_source_popup_and_indicator_follows(qapp: Any, conn: Any) -> None:
    controller = _controller(conn)
    chat = ChatController(FakeEngine())
    qml = QQmlApplicationEngine()
    qml.rootContext().setContextProperty("chat", chat)
    qml.rootContext().setContextProperty("observe", controller)
    qml.load(QUrl.fromLocalFile(str(QML_MAIN)))
    roots = qml.rootObjects()
    assert roots, "Main.qml não carregou"
    root: QObject = roots[0]

    toggle = root.findChild(QObject, "observeToggle")
    popup = root.findChild(QObject, "observePopup")
    indicator = root.findChild(QObject, "observeIndicator")
    assert toggle is not None and popup is not None and indicator is not None
    assert indicator.property("visible") is False
    assert root.findChild(QObject, "observeSource_apps") is not None

    QMetaObject.invokeMethod(toggle, "click", Qt.ConnectionType.DirectConnection)
    assert popup.property("visible") is True
    assert controller.property("active") is False

    controller.startWith(["historico"], [])
    assert indicator.property("visible") is True
    assert str(indicator.property("text")).startswith("Observação ligada")


def test_plain_text_is_recorded_as_message_only_while_on(qapp: Any, conn: Any) -> None:
    session = ObservationSession(ObserveRepository(conn))
    controller = ObserveController(
        session, ObserveRepository(conn), history=JarbasHistoryCollector(session)
    )

    asyncio.run(controller.handle_text("que horas são"))
    assert conn.execute("SELECT COUNT(*) FROM observe_events").fetchone()[0] == 0

    session.start()
    asyncio.run(controller.handle_text("que horas são"))
    rows = conn.execute("SELECT kind, detail FROM observe_events").fetchall()
    assert [tuple(r) for r in rows] == [("mensagem", "{}")]


def test_suggestion_without_observed_data_does_not_call_engine(qapp: Any, conn: Any) -> None:
    repo = ObserveRepository(conn)
    engine = FakeEngine(script=[[TextDelta("não deveria"), Done()]])
    controller = ObserveController(ObservationSession(repo), repo, engine=engine)

    reply = asyncio.run(controller.handle_text("o que dá para automatizar?"))

    assert reply == NO_DATA_REPLY
    assert engine.calls == []


def test_suggestion_then_create_makes_a_disabled_draft(qapp: Any, conn: Any) -> None:
    repo = ObserveRepository(conn)
    session = ObservationSession(repo)
    session.start(frozenset({"navegador"}))
    session.record("navegador", "visita", {"dominio": "bank.example.com"})
    engine = FakeEngine(script=[[TextDelta("Relatório do banco\nAbra toda segunda."), Done()]])
    automations = AutomationRepository(conn)
    controller = ObserveController(session, repo, engine=engine, automations=automations)

    suggestion = asyncio.run(controller.handle_text("o que dá para automatizar?"))
    created = asyncio.run(controller.handle_text("criar automação"))

    assert suggestion == "Relatório do banco\nAbra toda segunda."
    assert "desativado" in created
    stored = automations.list()
    assert len(stored) == 1
    assert stored[0].active is False
    assert stored[0].approved is False


def test_create_without_suggestion_says_what_to_do(qapp: Any, conn: Any) -> None:
    repo = ObserveRepository(conn)
    controller = ObserveController(
        ObservationSession(repo), repo, automations=AutomationRepository(conn)
    )

    assert asyncio.run(controller.handle_text("criar automação")) == NO_SUGGESTION_REPLY


def test_fechar_o_app_grava_a_janela_aberta_e_fecha_a_sessao(
    qapp: Any, conn: Any, tmp_path: Path
) -> None:
    from jarbas.observe.collectors.windows_activity import WindowSample
    from jarbas.observe.runner import ObservationRunner

    class Janela:
        def sample(self) -> WindowSample:
            return WindowSample(process="notepad.exe", title="nota")

    agora = [1000.0]
    repo = ObserveRepository(conn)
    session = ObservationSession(repo)
    runner = ObservationRunner(session, Janela(), [tmp_path], clock=lambda: agora[0])
    controller = ObserveController(session, repo, runner=runner)
    controller.startWith(["apps"], [])
    asyncio.run(runner.tick())
    agora[0] += 30

    controller.shutdown()  # o app fecha sem o loop asyncio rodar o desligamento normal

    assert not session.active
    rows = conn.execute("SELECT source, duration_s FROM observe_events").fetchall()
    assert rows == [("apps", 30.0)]
    assert (
        conn.execute("SELECT COUNT(*) FROM observe_sessions WHERE ended_at IS NULL").fetchone()[0]
        == 0
    )
