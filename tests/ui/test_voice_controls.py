"""Botão Falar da tela: liga e desliga a captura, e mostra a falha do microfone."""

import array
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QUrl
from PySide6.QtQml import QQmlApplicationEngine
from pytestqt.qtbot import QtBot

from jarbas.engines.fake import FakeEngine
from jarbas.ui.chat import ChatController
from jarbas.voice.capture import VoiceCapture

QML_MAIN = Path(__file__).resolve().parents[2] / "src" / "jarbas" / "ui" / "qml" / "Main.qml"


class _Mic:
    """Microfone simulado: entrega um bloco de silêncio-baixo ao abrir."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail

    def __call__(self, on_block: Any) -> "_Stream":
        if self.fail:
            raise OSError("sem dispositivo de entrada")
        return _Stream(on_block)


class _Stream:
    def __init__(self, on_block: Any) -> None:
        self.on_block = on_block

    def start(self) -> None:
        self.on_block(array.array("h", [600] * 800).tobytes())

    def stop(self) -> None:
        pass

    def close(self) -> None:
        pass


def _load(
    voice: VoiceCapture, qapp: Any, wake: QObject | None = None
) -> tuple[QQmlApplicationEngine, QObject]:
    chat = ChatController(FakeEngine(script=[]))
    qml = QQmlApplicationEngine()
    qml.rootContext().setContextProperty("chat", chat)
    qml.rootContext().setContextProperty("voice", voice)
    qml.rootContext().setContextProperty("wake", wake)
    qml.load(QUrl.fromLocalFile(str(QML_MAIN)))
    roots = qml.rootObjects()
    assert roots, "Main.qml não carregou"
    return qml, roots[0]


def test_talk_button_records_audio_on_press_and_release(qtbot: QtBot, qapp: Any) -> None:
    voice = VoiceCapture(stream_factory=_Mic())
    finished: list[bytes] = []
    voice.captureFinished.connect(finished.append)
    _qml, root = _load(voice, qapp)

    button = root.findChild(QObject, "talkButton")
    assert button is not None
    button.click()  # press + release: abre, grava e fecha

    assert not voice.listening
    assert len(finished) == 1 and len(finished[0]) == 800 * 2


def test_talk_button_shows_error_when_microphone_fails(qtbot: QtBot, qapp: Any) -> None:
    voice = VoiceCapture(stream_factory=_Mic(fail=True))
    _qml, root = _load(voice, qapp)

    button = root.findChild(QObject, "talkButton")
    assert button is not None
    button.click()

    label = root.findChild(QObject, "voiceError")
    assert label is not None
    qtbot.waitUntil(lambda: bool(label.property("visible")), timeout=2000)
    assert "microfone" in str(label.property("text"))


def test_talk_button_shows_the_configured_key(qtbot: QtBot, qapp: Any) -> None:
    # Guarda a captura: sem referência, o Python a destrói e a tela recebe `voice` nulo.
    voice = VoiceCapture(stream_factory=_Mic(), talk_key="F9")
    _qml, root = _load(voice, qapp)
    button = root.findChild(QObject, "talkButton")
    assert button is not None
    assert button.property("text") == "Falar (F9)"


def test_wake_indicator_hidden_in_push_to_talk_mode(qtbot: QtBot, qapp: Any) -> None:
    _qml, root = _load(VoiceCapture(stream_factory=_Mic()), qapp, wake=None)
    indicator = root.findChild(QObject, "wakeIndicator")
    assert indicator is not None
    assert indicator.property("visible") is False


def test_wake_indicator_shows_open_microphone(qtbot: QtBot, qapp: Any) -> None:
    import asyncio

    from jarbas.voice.wake_word import WakeWordListener

    class _Rec:
        def AcceptWaveform(self, data: bytes) -> bool:  # noqa: N802
            return False

        def Result(self) -> str:  # noqa: N802
            return "{}"

        def PartialResult(self) -> str:  # noqa: N802
            return "{}"

        def Reset(self) -> None:  # noqa: N802
            pass

    class _Silent(_Stream):
        def start(self) -> None:
            pass

    wake = WakeWordListener(recognizer_factory=_Rec, stream_factory=_Silent)
    asyncio.run(wake.start())
    _qml, root = _load(VoiceCapture(stream_factory=_Mic()), qapp, wake=wake)

    indicator = root.findChild(QObject, "wakeIndicator")
    assert indicator is not None
    qtbot.waitUntil(lambda: bool(indicator.property("visible")), timeout=2000)
    assert "Jarbas" in str(indicator.property("text"))
