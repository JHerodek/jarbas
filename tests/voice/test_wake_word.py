"""Palavra de ativação com reconhecedor e microfone simulados."""

import array
import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from pytestqt.qtbot import QtBot

from jarbas.voice.capture import BLOCK_FRAMES, SAMPLE_RATE
from jarbas.voice.wake_word import (
    MAX_COMMAND_SECONDS,
    NO_SPEECH_SECONDS,
    SILENCE_SECONDS,
    WakeWordDetector,
    WakeWordListener,
    WakeWordModelMissing,
    vosk_recognizer_factory,
)

BLOCKS_PER_SECOND = SAMPLE_RATE // BLOCK_FRAMES
WAKE = b"\x01\x00" * BLOCK_FRAMES  # bloco que o reconhecedor falso entende como "jarbas"


def pcm(value: int) -> bytes:
    return array.array("h", [value] * BLOCK_FRAMES).tobytes()


LOUD = pcm(8000)
QUIET = pcm(0)


class FakeRecognizer:
    """Reconhece "jarbas" no bloco WAKE; o resto é [unk]."""

    def __init__(self) -> None:
        self.last = b""
        self.resets = 0

    def AcceptWaveform(self, data: bytes) -> bool:  # noqa: N802
        self.last = data
        return data == WAKE

    def Result(self) -> str:  # noqa: N802
        return json.dumps({"text": "jarbas" if self.last == WAKE else ""})

    def PartialResult(self) -> str:  # noqa: N802
        return json.dumps({"partial": ""})

    def Reset(self) -> None:  # noqa: N802
        self.resets += 1


class FakeStream:
    def __init__(self, on_block: Any, script: list[bytes]) -> None:
        self.on_block = on_block
        self.script = script
        self.closed = False

    def start(self) -> None:
        for block in self.script:
            self.on_block(block)

    def stop(self) -> None:
        pass

    def close(self) -> None:
        self.closed = True


def _listener(script: list[bytes], fail_mic: bool = False) -> WakeWordListener:
    def stream_factory(on_block: Any) -> FakeStream:
        if fail_mic:
            raise OSError("sem dispositivo de entrada")
        return FakeStream(on_block, script)

    return WakeWordListener(recognizer_factory=FakeRecognizer, stream_factory=stream_factory)


def _blocks(block: bytes, seconds: float) -> list[bytes]:
    return [block] * int(seconds * BLOCKS_PER_SECOND)


def test_detector_fires_only_on_the_wake_word() -> None:
    recognizer = FakeRecognizer()
    detector = WakeWordDetector(recognizer)
    assert detector.feed(LOUD) is False
    assert detector.feed(WAKE) is True
    assert recognizer.resets == 1


def test_speech_after_wake_word_is_delivered_after_silence(qtbot: QtBot) -> None:
    speech = _blocks(LOUD, 1)
    script = _blocks(LOUD, 1) + [WAKE] + speech + _blocks(QUIET, SILENCE_SECONDS + 0.2)
    listener = _listener(script)
    delivered: list[bytes] = []
    listener.captureFinished.connect(delivered.append)

    asyncio.run(listener.start())

    assert len(delivered) == 1
    assert delivered[0].startswith(b"".join(speech))
    assert not delivered[0].startswith(WAKE)  # a palavra não entra no comando
    assert listener.active


def test_audio_without_wake_word_is_never_delivered(qtbot: QtBot) -> None:
    listener = _listener(_blocks(LOUD, 3) + _blocks(QUIET, 3))
    delivered: list[bytes] = []
    listener.captureFinished.connect(delivered.append)

    asyncio.run(listener.start())

    assert delivered == []


def test_wake_word_followed_by_silence_gives_up_without_delivering(qtbot: QtBot) -> None:
    listener = _listener([WAKE] + _blocks(QUIET, NO_SPEECH_SECONDS + 0.5))
    delivered: list[bytes] = []
    listener.captureFinished.connect(delivered.append)

    asyncio.run(listener.start())

    assert delivered == []


def test_long_speech_is_cut_at_the_limit(qtbot: QtBot) -> None:
    listener = _listener([WAKE] + _blocks(LOUD, MAX_COMMAND_SECONDS + 2))
    delivered: list[bytes] = []
    listener.captureFinished.connect(delivered.append)

    asyncio.run(listener.start())

    assert len(delivered) == 1
    assert len(delivered[0]) <= (MAX_COMMAND_SECONDS + 0.1) * SAMPLE_RATE * 2


def test_stop_closes_the_microphone(qtbot: QtBot) -> None:
    listener = _listener([])
    asyncio.run(listener.start())
    assert listener.active
    listener.stop()
    assert not listener.active


def test_missing_model_is_reported_and_microphone_stays_closed(
    qtbot: QtBot, tmp_path: Path
) -> None:
    opened: list[int] = []

    def stream_factory(on_block: Any) -> FakeStream:
        opened.append(1)
        return FakeStream(on_block, [])

    listener = WakeWordListener(
        recognizer_factory=vosk_recognizer_factory(tmp_path / "nao-existe"),
        stream_factory=stream_factory,
    )
    asyncio.run(listener.start())

    assert "Vosk" in listener.error
    assert not listener.active
    assert opened == []


def test_microphone_failure_is_reported(qtbot: QtBot) -> None:
    listener = _listener([], fail_mic=True)
    asyncio.run(listener.start())
    assert "microfone" in listener.error
    assert not listener.active


def test_vosk_factory_never_downloads(tmp_path: Path) -> None:
    with pytest.raises(WakeWordModelMissing, match="alphacephei.com"):
        vosk_recognizer_factory(tmp_path / "vosk")()


def test_portaudio_error_is_reported_and_stream_closed(qtbot: QtBot) -> None:
    class PortAudioLikeError(Exception):
        pass

    streams: list[FakeStream] = []

    class Failing(FakeStream):
        def start(self) -> None:
            raise PortAudioLikeError("Error querying device -1")

    def stream_factory(on_block: Any) -> FakeStream:
        stream = Failing(on_block, [])
        streams.append(stream)
        return stream

    listener = WakeWordListener(recognizer_factory=FakeRecognizer, stream_factory=stream_factory)
    asyncio.run(listener.start())
    assert "microfone" in listener.error
    assert not listener.active
    assert streams[0].closed
