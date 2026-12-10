"""Conversa completa por voz: falar → transcrever → responder → falar (AC011 da spec de voz).

Transcritor, motor, voz e microfone são simulados; nenhum modelo, API ou áudio real é usado.
"""

import asyncio
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
import qasync
from pytestqt.qtbot import QtBot

from jarbas.engines.base import Done, TextDelta
from jarbas.engines.fake import FakeEngine
from jarbas.storage.chat_repository import ChatRepository
from jarbas.storage.db import Database
from jarbas.tools.basic import build_basic_tools
from jarbas.tools.files import build_file_tools
from jarbas.tools.registry import ToolRegistry
from jarbas.ui.chat import VOICE_UNAVAILABLE, ChatController, VoiceServices
from jarbas.voice.commands import NOT_HEARD, VoiceRouter
from jarbas.voice.stt import ModelMissingError
from jarbas.voice.tts import WORD_AMPLITUDE, Speaker

AUDIO = b"\x01\x00" * 1600  # 0,1 s de áudio simulado


class FakeTranscriber:
    def __init__(self, text: str | None = None, error: Exception | None = None) -> None:
        self.text = text
        self.error = error
        self.events: list[str] = []

    async def transcribe(self, audio: bytes) -> str:
        self.events.append("transcreveu")
        if self.error is not None:
            raise self.error
        return self.text or ""


class FakeSpeechBackend:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.spoken: list[str] = []

    def speak(self, text: str, on_word: Any, on_viseme: Any = None) -> None:
        self.spoken.append(text)
        self.events.append(f"falou:{text}")
        if on_viseme is not None:
            on_viseme("open")  # como a Piper: o formato de boca do fonema que soa
        on_word()


@pytest.fixture
def loop(qapp: Any) -> Iterator[qasync.QEventLoop]:
    loop = qasync.QEventLoop(qapp)
    asyncio.set_event_loop(loop)
    yield loop
    asyncio.set_event_loop(None)
    loop.close()


def _registry(folder: Path | None = None) -> ToolRegistry:
    registry = build_basic_tools(ToolRegistry(), now=lambda: datetime(2026, 12, 10, 14, 5))
    if folder is not None:
        build_file_tools(registry, [folder])
    return registry


def _controller(
    tmp_path: Path,
    engine: FakeEngine,
    transcriber: FakeTranscriber,
    speech: FakeSpeechBackend,
) -> ChatController:
    transcriber.events = speech.events  # uma única linha do tempo para os dois
    database = Database(tmp_path / "jarbas.sqlite3")
    conn = database.connect()
    database.upgrade(conn)
    services = VoiceServices(
        transcriber=transcriber,  # type: ignore[arg-type]  # simulado com a mesma interface
        router=VoiceRouter(_registry(tmp_path)),
        speaker=Speaker(backend=speech),
    )
    return ChatController(engine, ChatRepository(conn), voice=services)


def _run(loop: qasync.QEventLoop, controller: ChatController, audio: bytes = AUDIO) -> None:
    controller.handleVoiceAudio(audio)
    assert controller.last_voice_task is not None
    loop.run_until_complete(controller.last_voice_task)


def test_full_voice_turn_transcribes_answers_and_speaks(
    tmp_path: Path, loop: qasync.QEventLoop, qapp: Any, qtbot: QtBot
) -> None:
    events: list[str] = []
    transcriber = FakeTranscriber(text="conte algo")
    speech = FakeSpeechBackend(events)
    engine = FakeEngine(script=[[TextDelta("Boa noite, "), TextDelta("senhor."), Done()]])
    controller = _controller(tmp_path, engine, transcriber, speech)
    faces: list[str] = []
    controller.faceStateChanged.connect(lambda: faces.append(controller.faceState))

    _run(loop, controller)

    assert controller.messages == [
        {"role": "user", "content": "conte algo"},
        {"role": "assistant", "content": "Boa noite, senhor."},
    ]
    # Ordem: transcrever antes de falar, e a fala só depois da resposta completa.
    assert events == ["transcreveu", "falou:Boa noite, senhor."]
    assert speech.spoken == ["Boa noite, senhor."]
    assert faces == ["thinking", "speaking", "idle"]


def test_table_command_is_answered_and_spoken_without_engine(
    tmp_path: Path, loop: qasync.QEventLoop, qapp: Any
) -> None:
    events: list[str] = []
    engine = FakeEngine(script=[])
    controller = _controller(
        tmp_path, engine, FakeTranscriber("que horas são"), FakeSpeechBackend(events)
    )

    _run(loop, controller)

    assert engine.calls == []  # script antes de LLM
    assert controller.messages[-1] == {"role": "assistant", "content": "São 14h05."}
    assert events == ["transcreveu", "falou:São 14h05."]


def test_empty_transcription_asks_to_repeat_without_running_anything(
    tmp_path: Path, loop: qasync.QEventLoop, qapp: Any
) -> None:
    events: list[str] = []
    engine = FakeEngine(script=[])
    controller = _controller(tmp_path, engine, FakeTranscriber(""), FakeSpeechBackend(events))

    _run(loop, controller)

    assert engine.calls == []
    assert controller.messages == [{"role": "assistant", "content": NOT_HEARD}]
    assert events == ["transcreveu", f"falou:{NOT_HEARD}"]


def test_missing_model_is_reported_and_spoken_briefly(
    tmp_path: Path, loop: qasync.QEventLoop, qapp: Any
) -> None:
    events: list[str] = []
    engine = FakeEngine(script=[])
    transcriber = FakeTranscriber(error=ModelMissingError("modelo 'small' não encontrado"))
    controller = _controller(tmp_path, engine, transcriber, FakeSpeechBackend(events))

    _run(loop, controller)

    assert engine.calls == []
    assert "small" in controller.notice
    assert events == ["transcreveu", f"falou:{VOICE_UNAVAILABLE}"]


def test_short_tap_without_audio_does_nothing(
    tmp_path: Path, loop: qasync.QEventLoop, qapp: Any
) -> None:
    events: list[str] = []
    controller = _controller(
        tmp_path, FakeEngine(script=[]), FakeTranscriber("oi"), FakeSpeechBackend(events)
    )

    controller.handleVoiceAudio(b"")

    assert controller.last_voice_task is None
    assert events == []


def test_speech_amplitude_reaches_the_controller_for_the_face(
    tmp_path: Path, loop: qasync.QEventLoop, qapp: Any, qtbot: QtBot
) -> None:
    events: list[str] = []
    engine = FakeEngine(script=[[TextDelta("Pronto."), Done()]])
    controller = _controller(tmp_path, engine, FakeTranscriber("oi"), FakeSpeechBackend(events))
    seen: list[float] = []
    controller.amplitudeChanged.connect(lambda: seen.append(controller.amplitude))

    _run(loop, controller)
    qtbot.waitUntil(lambda: 0.0 in seen, timeout=2000)

    assert WORD_AMPLITUDE in seen
    assert controller.amplitude == 0.0  # fim da fala: boca fechada


def test_speech_mouth_shape_reaches_the_controller_for_the_face(
    tmp_path: Path, loop: qasync.QEventLoop, qapp: Any, qtbot: QtBot
) -> None:
    events: list[str] = []
    engine = FakeEngine(script=[[TextDelta("Pronto."), Done()]])
    controller = _controller(tmp_path, engine, FakeTranscriber("oi"), FakeSpeechBackend(events))
    seen: list[str] = []
    controller.visemeChanged.connect(lambda: seen.append(controller.viseme))

    _run(loop, controller)
    # Fim da fala: a linha de voz volta a ficar parada, mesmo com formatos ainda na fila.
    qtbot.waitUntil(lambda: "open" in seen and controller.viseme == "", timeout=2000)
    qtbot.wait(50)
    assert controller.viseme == ""


def _confirm_flow(
    tmp_path: Path, loop: qasync.QEventLoop, answer_on_screen: bool
) -> tuple[ChatController, Path, list[str]]:
    events: list[str] = []
    target = tmp_path / "nota.txt"
    transcriber = FakeTranscriber(f"grava oi no arquivo {target}")
    controller = _controller(
        tmp_path, FakeEngine(script=[]), transcriber, FakeSpeechBackend(events)
    )
    _run(loop, controller)
    assert controller.voicePrompt == f"Confirma gravar em {target}? Diga sim ou não."
    assert not target.exists()

    if answer_on_screen:
        controller.confirmVoice()
    else:
        controller.cancelVoice()
    assert controller.last_voice_task is not None
    loop.run_until_complete(controller.last_voice_task)
    return controller, target, events


def test_screen_yes_button_confirms_the_spoken_write(
    tmp_path: Path, loop: qasync.QEventLoop, qapp: Any
) -> None:
    controller, target, events = _confirm_flow(tmp_path, loop, answer_on_screen=True)

    assert target.read_text(encoding="utf-8") == "oi"
    assert controller.voicePrompt == ""
    assert events[-1] == f"falou:gravado: {target}"


def test_screen_no_button_cancels_the_spoken_write(
    tmp_path: Path, loop: qasync.QEventLoop, qapp: Any
) -> None:
    controller, target, events = _confirm_flow(tmp_path, loop, answer_on_screen=False)

    assert not target.exists()
    assert controller.voicePrompt == ""
    assert events[-1] == "falou:Cancelado."
