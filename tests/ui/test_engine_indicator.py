import asyncio
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import qasync
from PySide6.QtCore import QMetaObject, QObject, Qt, QUrl
from PySide6.QtQml import QQmlApplicationEngine
from pytestqt.qtbot import QtBot

from jarbas.engines.base import Done, EngineQuotaExceeded, TextDelta
from jarbas.engines.fake import FakeEngine
from jarbas.engines.local import LocalEngine
from jarbas.engines.router import EngineRouter
from jarbas.tools.registry import ToolRegistry
from jarbas.ui.chat import (
    AUTO_HINT_WITH_CLAUDE,
    AUTO_HINT_WITHOUT_CLAUDE,
    GEMMA_SWITCH_NOTICE,
    SWITCH_NOTICE,
    ChatController,
    gemma_switch_notice,
)

QML_MAIN = Path(__file__).resolve().parents[2] / "src" / "jarbas" / "ui" / "qml" / "Main.qml"
OK = [TextDelta("resposta"), Done()]
LOCAL_URL = "http://127.0.0.1:56379"


@pytest.fixture
def loop(qapp: Any) -> Iterator[qasync.QEventLoop]:
    loop = qasync.QEventLoop(qapp)
    asyncio.set_event_loop(loop)
    yield loop
    asyncio.set_event_loop(None)
    loop.close()


def _load_screen(controller: ChatController) -> tuple[QQmlApplicationEngine, QObject]:
    qml = QQmlApplicationEngine()
    qml.rootContext().setContextProperty("chat", controller)
    qml.load(QUrl.fromLocalFile(str(QML_MAIN)))
    roots = qml.rootObjects()
    assert roots, "Main.qml não carregou"
    return qml, roots[0]


def _send(root: QObject, text: str) -> None:
    input_field = root.findChild(QObject, "input")
    send_button = root.findChild(QObject, "sendButton")
    assert input_field is not None and send_button is not None
    input_field.setProperty("text", text)
    QMetaObject.invokeMethod(send_button, "click", Qt.ConnectionType.DirectConnection)


def _run(loop: qasync.QEventLoop, controller: ChatController) -> None:
    assert controller.last_task is not None
    loop.run_until_complete(controller.last_task)


def _router(primary: FakeEngine, fallback: FakeEngine | None, mode: str = "auto") -> EngineRouter:
    return EngineRouter(primary, fallback, mode=mode)  # type: ignore[arg-type]


def test_indicador_mostra_o_motor_principal_antes_da_primeira_resposta() -> None:
    controller = ChatController(_router(FakeEngine(name="claude"), FakeEngine(name="gemini")))

    assert controller.engineLabel == "Motor: Claude"
    assert controller.notice == ""


def test_troca_automatica_atualiza_indicador_e_mostra_aviso(
    qtbot: QtBot, loop: qasync.QEventLoop, qapp: Any
) -> None:
    primary = FakeEngine(name="claude", script=[EngineQuotaExceeded("cota")])
    fallback = FakeEngine(name="gemini", script=[OK])
    controller = ChatController(_router(primary, fallback))
    _qml, root = _load_screen(controller)

    _send(root, "oi")
    _run(loop, controller)

    assert controller.engineLabel == "Motor: Gemini"
    assert controller.notice == SWITCH_NOTICE
    label = root.findChild(QObject, "engineLabel")
    notice = root.findChild(QObject, "notice")
    assert label is not None and notice is not None
    qtbot.waitUntil(lambda: label.property("text") == "Motor: Gemini", timeout=2000)
    qtbot.waitUntil(lambda: notice.property("visible") is True, timeout=2000)


def test_resposta_sem_troca_nao_mostra_aviso(loop: qasync.QEventLoop, qapp: Any) -> None:
    controller = ChatController(
        _router(FakeEngine(name="claude", script=[OK]), FakeEngine(name="gemini"))
    )
    _qml, root = _load_screen(controller)

    _send(root, "oi")
    _run(loop, controller)

    assert controller.engineLabel == "Motor: Claude"
    assert controller.notice == ""


def test_aviso_some_na_mensagem_seguinte(loop: qasync.QEventLoop, qapp: Any) -> None:
    primary = FakeEngine(name="claude", script=[EngineQuotaExceeded("cota"), OK])
    fallback = FakeEngine(name="gemini", script=[OK])
    # retry_after=0: o Claude volta logo, então a segunda mensagem não passa pelo Gemini.
    router = EngineRouter(primary, fallback, mode="auto", retry_after=0)  # type: ignore[arg-type]
    controller = ChatController(router)
    _qml, root = _load_screen(controller)

    _send(root, "primeira")
    _run(loop, controller)
    assert controller.notice == SWITCH_NOTICE

    controller.send("segunda")
    _run(loop, controller)
    assert controller.notice == ""


def test_seletor_de_modo_muda_o_roteador_e_avisa_quem_grava(
    loop: qasync.QEventLoop, qapp: Any
) -> None:
    gravados: list[str] = []
    router = _router(FakeEngine(name="claude"), FakeEngine(name="gemini"), mode="auto")
    controller = ChatController(router, on_mode_changed=gravados.append)

    controller.setEngineMode("gemini")

    assert router.mode == "gemini"
    assert gravados == ["gemini"]
    assert controller.engineMode == "gemini"


def test_modo_invalido_e_ignorado(loop: qasync.QEventLoop, qapp: Any) -> None:
    gravados: list[str] = []
    router = _router(FakeEngine(name="claude"), FakeEngine(name="gemini"), mode="auto")
    controller = ChatController(router, on_mode_changed=gravados.append)

    controller.setEngineMode("apagar")

    assert router.mode == "auto"
    assert gravados == []


def test_seletor_da_tela_mostra_o_modo_atual(loop: qasync.QEventLoop, qapp: Any) -> None:
    controller = ChatController(
        _router(FakeEngine(name="claude"), FakeEngine(name="gemini"), mode="claude")
    )
    _qml, root = _load_screen(controller)

    mode_box = root.findChild(QObject, "modeBox")
    assert mode_box is not None
    assert mode_box.property("currentText") == "claude"


def test_indicador_sem_roteador_mostra_o_nome_do_motor(loop: qasync.QEventLoop, qapp: Any) -> None:
    controller = ChatController(FakeEngine(name="claude"))

    assert controller.engineLabel == "Motor: Claude"
    assert controller.engineMode == ""


def test_troca_ate_o_gemma_mostra_o_aviso_de_qualidade(
    qtbot: QtBot, loop: qasync.QEventLoop, qapp: Any
) -> None:
    primary = FakeEngine(name="claude", script=[EngineQuotaExceeded("cota")])
    fallback = FakeEngine(name="gemini", script=[EngineQuotaExceeded("cota")])
    local = FakeEngine(name="gemma", script=[OK])
    router = EngineRouter(primary, fallback, mode="auto", local=local)  # type: ignore[arg-type]
    controller = ChatController(router)
    _qml, root = _load_screen(controller)

    _send(root, "oi")
    _run(loop, controller)

    assert controller.engineLabel == "Motor: IA local"
    assert controller.notice == GEMMA_SWITCH_NOTICE
    assert "pior e mais devagar" in controller.notice
    label = root.findChild(QObject, "engineLabel")
    assert label is not None
    qtbot.waitUntil(lambda: label.property("text") == "Motor: IA local", timeout=2000)


def test_seletor_da_tela_oferece_o_modo_gemma(loop: qasync.QEventLoop, qapp: Any) -> None:
    router = EngineRouter(FakeEngine(name="claude"), FakeEngine(name="gemini"), mode="auto")
    controller = ChatController(router)
    _qml, root = _load_screen(controller)

    mode_box = root.findChild(QObject, "modeBox")
    assert mode_box is not None
    assert "gemma" in mode_box.property("model")

    controller.setEngineMode("gemma")
    assert router.mode == "gemma"


def test_indicador_da_ia_local_mostra_o_modelo(qapp: Any) -> None:
    local = LocalEngine("Você é o Jarbas.", ToolRegistry(), model="qwen3-4b", url=LOCAL_URL)
    controller = ChatController(local)

    assert controller.engineLabel == "Motor: IA local · qwen3-4b"


def test_aviso_de_troca_para_a_ia_local_mostra_o_modelo() -> None:
    assert gemma_switch_notice("qwen3-4b").startswith(
        "Claude e Gemini estão indisponíveis: esta resposta veio da IA local · qwen3-4b."
    )
    assert gemma_switch_notice() == GEMMA_SWITCH_NOTICE


def test_dica_do_automatico_acompanha_o_interruptor_do_claude(qapp: Any) -> None:
    controller = ChatController(_router(FakeEngine(name="claude"), FakeEngine(name="gemini")))

    assert controller.autoHint == AUTO_HINT_WITH_CLAUDE
    controller.setClaudeEnabled(False)
    assert controller.autoHint == AUTO_HINT_WITHOUT_CLAUDE
    controller.setClaudeEnabled(True)
    assert controller.autoHint == AUTO_HINT_WITH_CLAUDE


def test_com_claude_desligado_a_troca_pula_o_claude_e_avisa(
    qtbot: QtBot, loop: qasync.QEventLoop, qapp: Any
) -> None:
    primary = FakeEngine(name="claude", script=[])  # não pode ser chamado
    fallback = FakeEngine(name="gemini", script=[EngineQuotaExceeded("cota")])
    local = FakeEngine(name="gemma", script=[OK])
    router = EngineRouter(
        primary,  # type: ignore[arg-type]
        fallback,  # type: ignore[arg-type]
        mode="auto",
        local=local,  # type: ignore[arg-type]
        claude_enabled=False,
    )
    controller = ChatController(router)
    _qml, root = _load_screen(controller)

    _send(root, "oi")
    _run(loop, controller)

    assert primary.calls == []
    assert controller.engineLabel == "Motor: IA local"
    assert controller.notice == GEMMA_SWITCH_NOTICE
