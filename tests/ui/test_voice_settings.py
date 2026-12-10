"""Escolha da voz nas configurações: lista fechada, download em segundo plano e tela.

O download e a fala são simulados; nada vai à rede e nenhum modelo real é carregado.
"""

import asyncio
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import qasync
from PySide6.QtCore import QObject, QUrl
from PySide6.QtQml import QQmlApplicationEngine
from pytestqt.qtbot import QtBot

from jarbas.engines.fake import FakeEngine
from jarbas.ui.chat import ChatController
from jarbas.ui.voice_settings import (
    DOWNLOAD_DONE,
    DOWNLOAD_FAILED,
    NOT_DOWNLOADED,
    VoiceSettingsController,
)
from jarbas.voice.capture import VoiceCapture
from jarbas.voice.piper_voices import (
    VoiceDownloadError,
    config_path,
    model_path,
    piper_voice,
)

QML_MAIN = Path(__file__).resolve().parents[2] / "src" / "jarbas" / "ui" / "qml" / "Main.qml"


@pytest.fixture
def loop(qapp: Any) -> Iterator[qasync.QEventLoop]:
    loop = qasync.QEventLoop(qapp)
    asyncio.set_event_loop(loop)
    yield loop
    loop.close()  # encerra as threads do download simulado
    asyncio.set_event_loop(None)


def _fake_download(voice_id: str, models_dir: Path) -> None:
    voice = piper_voice(voice_id)
    model_path(models_dir, voice).parent.mkdir(parents=True, exist_ok=True)
    model_path(models_dir, voice).write_bytes(b"modelo")
    config_path(models_dir, voice).write_bytes(b"{}")


def _controller(
    tmp_path: Path, saved: list[str], previews: list[str] | None = None, downloader: Any = None
) -> VoiceSettingsController:
    return VoiceSettingsController(
        tmp_path,
        "faber",
        on_save=saved.append,
        on_preview=(previews.append if previews is not None else None),
        downloader=downloader or _fake_download,
    )


def test_lists_four_piper_voices_and_the_windows_voice(qapp: Any, tmp_path: Path) -> None:
    controller = _controller(tmp_path, [])

    ids = [option["id"] for option in controller.voiceOptions]

    assert ids == ["faber", "cadu", "jeff", "edresson", "windows"]
    assert controller.ttsVoice == "faber"
    assert controller.downloadedVoices == ["windows"]
    assert controller.statusOf("faber") == NOT_DOWNLOADED
    assert "CC BY 4.0" in controller.voiceOptions[3]["credit"]


def test_saves_only_voices_from_the_closed_list(qapp: Any, tmp_path: Path) -> None:
    saved: list[str] = []
    controller = _controller(tmp_path, saved)

    controller.saveVoice("cadu")
    controller.saveVoice("rm -rf")

    assert saved == ["cadu"]
    assert controller.ttsVoice == "cadu"


def test_preview_plays_the_chosen_voice_without_saving(qapp: Any, tmp_path: Path) -> None:
    saved: list[str] = []
    previews: list[str] = []
    controller = _controller(tmp_path, saved, previews)

    controller.previewVoice("jeff")
    controller.previewVoice("outra")

    assert previews == ["jeff"]
    assert saved == [] and controller.ttsVoice == "faber"


def test_download_runs_in_background_and_updates_the_list(
    qapp: Any, tmp_path: Path, loop: qasync.QEventLoop
) -> None:
    controller = _controller(tmp_path, [])

    controller.downloadVoice("cadu")
    assert controller.downloadingVoice == "cadu"
    controller.downloadVoice("jeff")  # um download por vez: este é ignorado
    assert controller.last_task is not None
    loop.run_until_complete(controller.last_task)

    assert controller.downloadingVoice == ""
    assert controller.downloadedVoices == ["cadu", "windows"]
    assert controller.message == DOWNLOAD_DONE


def test_failed_download_shows_message_and_keeps_voice_missing(
    qapp: Any, tmp_path: Path, loop: qasync.QEventLoop
) -> None:
    def broken(voice_id: str, models_dir: Path) -> None:
        raise VoiceDownloadError("hash diferente")

    controller = _controller(tmp_path, [], downloader=broken)

    controller.downloadVoice("faber")
    assert controller.last_task is not None
    loop.run_until_complete(controller.last_task)

    assert controller.message == DOWNLOAD_FAILED
    assert controller.downloadedVoices == ["windows"]


def test_settings_screen_shows_voice_choice(qtbot: QtBot, qapp: Any, tmp_path: Path) -> None:
    saved: list[str] = []
    controller = _controller(tmp_path, saved)
    qml = QQmlApplicationEngine()
    warnings: list[str] = []
    qml.warnings.connect(lambda items: warnings.extend(str(w) for w in items))
    chat = ChatController(FakeEngine(script=[]))
    voice = VoiceCapture()
    qml.rootContext().setContextProperty("chat", chat)
    qml.rootContext().setContextProperty("voice", voice)
    qml.rootContext().setContextProperty("wake", None)
    qml.rootContext().setContextProperty("voiceSettings", controller)
    qml.load(QUrl.fromLocalFile(str(QML_MAIN)))
    root = qml.rootObjects()[0]
    popup = root.findChild(QObject, "settingsPopup")
    assert popup is not None
    popup.setProperty("visible", True)

    box = root.findChild(QObject, "voiceBox")
    download = root.findChild(QObject, "voiceDownloadButton")
    status = root.findChild(QObject, "voiceStatus")
    assert box is not None and download is not None and status is not None
    assert box.property("currentValue") == "faber"
    assert download.property("visible") is True
    assert NOT_DOWNLOADED in status.property("text")
    assert not [w for w in warnings if "voice" in w.lower()]

    _fake_download("faber", tmp_path)
    controller.downloadsChanged.emit()
    assert download.property("visible") is False
