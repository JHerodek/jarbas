from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QUrl
from PySide6.QtQml import QQmlApplicationEngine

from jarbas.engines.fake import FakeEngine
from jarbas.ui.chat import ChatController
from jarbas.ui.claude_login import (
    MANUAL_MESSAGE,
    NOT_INSTALLED_MESSAGE,
    OPENED_MESSAGE,
    open_claude_login,
)
from jarbas.ui.settings import SettingsController
from jarbas.voice.capture import VoiceCapture

QML_MAIN = Path(__file__).resolve().parents[2] / "src" / "jarbas" / "ui" / "qml" / "Main.qml"


def test_sem_claude_instalado_avisa_e_nao_abre_janela() -> None:
    launched: list[Any] = []

    message = open_claude_login(
        which=lambda _name: None,
        launch=lambda args: launched.append(args),
        platform="win32",
    )

    assert message == NOT_INSTALLED_MESSAGE
    assert launched == []


def test_no_windows_abre_janela_com_comando_fixo() -> None:
    launched: list[Any] = []

    message = open_claude_login(
        which=lambda _name: "C:/bin/claude.exe",
        launch=lambda args: launched.append(args),
        platform="win32",
    )

    assert message == OPENED_MESSAGE
    assert launched == [["cmd", "/c", "start", "Login do Claude", "cmd", "/k", "claude /login"]]


def test_fora_do_windows_pede_para_rodar_no_terminal() -> None:
    launched: list[Any] = []

    message = open_claude_login(
        which=lambda _name: "/usr/bin/claude",
        launch=lambda args: launched.append(args),
        platform="linux",
    )

    assert message == MANUAL_MESSAGE
    assert launched == []


def test_botao_de_login_mostra_resposta_na_tela(qapp: Any) -> None:
    chamadas: list[int] = []
    controller = SettingsController(
        gemini_model="",
        key_saved=False,
        claude_auth="login do Claude Code (assinatura)",
        on_save=lambda model, key: None,
        on_claude_login=lambda: chamadas.append(1) or "resposta de teste",
    )

    controller.openClaudeLogin()

    assert chamadas == [1]
    assert controller.claudeLoginMessage == "resposta de teste"


def test_botao_sem_callback_nao_quebra(qapp: Any) -> None:
    controller = SettingsController(
        gemini_model="",
        key_saved=False,
        claude_auth="",
        on_save=lambda model, key: None,
    )

    controller.openClaudeLogin()

    assert controller.claudeLoginMessage == ""


def test_tela_de_configuracoes_tem_botao_de_login(qapp: Any) -> None:
    chamadas: list[int] = []
    controller = SettingsController(
        gemini_model="",
        key_saved=False,
        claude_auth="não autenticado",
        on_save=lambda model, key: None,
        on_claude_login=lambda: chamadas.append(1) or "resposta de teste",
    )
    qml = QQmlApplicationEngine()
    warnings: list[str] = []
    qml.warnings.connect(lambda items: warnings.extend(str(w) for w in items))
    chat = ChatController(FakeEngine(script=[]))
    voice = VoiceCapture()
    qml.rootContext().setContextProperty("chat", chat)
    qml.rootContext().setContextProperty("voice", voice)
    qml.rootContext().setContextProperty("wake", None)
    qml.rootContext().setContextProperty("settings", controller)
    qml.load(QUrl.fromLocalFile(str(QML_MAIN)))
    root = qml.rootObjects()[0]
    root.findChild(QObject, "settingsPopup").setProperty("visible", True)

    button = root.findChild(QObject, "claudeLogin")
    message = root.findChild(QObject, "claudeLoginMessage")
    assert button is not None and message is not None
    assert message.property("visible") is False

    button.clicked.emit()

    assert chamadas == [1]
    assert message.property("text") == "resposta de teste"
    assert not [w for w in warnings if "claudeLogin" in w or "SettingsDialog" in w]
