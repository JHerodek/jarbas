"""Interruptor do Claude nas Configurações (spec claude-toggle, AC004)."""

from pathlib import Path
from typing import Any

from PySide6.QtCore import QMetaObject, QObject, Qt, QUrl
from PySide6.QtQml import QQmlApplicationEngine

from jarbas.engines.base import Done, TextDelta
from jarbas.engines.fake import FakeEngine
from jarbas.engines.router import EngineRouter
from jarbas.ui.chat import ChatController

QML_MAIN = Path(__file__).resolve().parents[2] / "src" / "jarbas" / "ui" / "qml" / "Main.qml"
OK = [TextDelta("resposta"), Done()]


def _router(mode: str) -> EngineRouter:
    return EngineRouter(
        FakeEngine(name="claude", script=[OK]),
        FakeEngine(name="gemini", script=[OK]),
        mode=mode,  # type: ignore[arg-type]
        local=FakeEngine(name="gemma"),
    )


def _load(controller: ChatController) -> tuple[QQmlApplicationEngine, QObject]:
    qml = QQmlApplicationEngine()
    qml.rootContext().setContextProperty("chat", controller)
    qml.load(QUrl.fromLocalFile(str(QML_MAIN)))
    roots = qml.rootObjects()
    assert roots, "Main.qml não carregou"
    return qml, roots[0]


def _find(root: QObject, name: str) -> QObject:
    found = root.findChild(QObject, name)
    assert found is not None, name
    return found


def test_desligar_pela_tela_esconde_o_claude_e_troca_o_modo(qapp: Any) -> None:
    modes: list[str] = []
    toggles: list[bool] = []
    router = _router("claude")
    controller = ChatController(
        router, on_mode_changed=modes.append, on_claude_enabled_changed=toggles.append
    )
    qml, root = _load(controller)
    switch = _find(root, "claudeEnabledSwitch")
    mode_box = _find(root, "modeBox")
    assert switch.property("checked") is True
    assert "claude" in list(mode_box.property("model"))

    QMetaObject.invokeMethod(switch, "click", Qt.ConnectionType.DirectConnection)

    assert toggles == [False]
    assert router.claude_enabled is False
    assert modes == ["auto"]
    assert router.mode == "auto"
    assert list(mode_box.property("model")) == ["auto", "gemini", "gemma"]
    assert mode_box.property("currentText") == "auto"
    assert controller.engineLabel == "Motor: Gemini"
    del qml


def test_religar_devolve_o_claude_ao_seletor(qapp: Any) -> None:
    router = _router("auto")
    router.claude_enabled = False
    controller = ChatController(router)
    qml, root = _load(controller)
    switch = _find(root, "claudeEnabledSwitch")
    mode_box = _find(root, "modeBox")
    assert switch.property("checked") is False
    assert "claude" not in list(mode_box.property("model"))

    QMetaObject.invokeMethod(switch, "click", Qt.ConnectionType.DirectConnection)

    assert router.claude_enabled is True
    assert list(mode_box.property("model")) == ["auto", "claude", "gemini", "gemma"]
    assert router.mode == "auto"
    del qml


def test_claude_desligado_nao_aceita_o_modo_claude(qapp: Any) -> None:
    router = _router("auto")
    router.claude_enabled = False
    controller = ChatController(router)

    controller.setEngineMode("claude")

    assert router.mode == "auto"


def test_resposta_do_gemini_com_claude_desligado_nao_mostra_aviso_de_troca(qapp: Any) -> None:
    import asyncio

    router = _router("auto")
    controller = ChatController(router)
    controller.setClaudeEnabled(False)

    asyncio.run(controller.submit("oi"))

    assert router.last_engine == "gemini"
    assert controller.engineLabel == "Motor: Gemini"
    assert controller.notice == ""
