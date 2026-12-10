"""Captura do microfone com fluxo de entrada simulado: nenhum microfone real é aberto."""

import array
import subprocess
import sys

import pytest
from pytestqt.qtbot import QtBot

from jarbas.voice.capture import (
    BLOCK_FRAMES,
    MAX_SECONDS,
    SAMPLE_RATE,
    MicrophoneCapture,
    MicrophoneError,
    VoiceCapture,
    block_amplitude,
)


def pcm(value: int, frames: int = BLOCK_FRAMES) -> bytes:
    """Bloco PCM int16 mono com o mesmo valor em todas as amostras."""
    return array.array("h", [value] * frames).tobytes()


class FakeStream:
    def __init__(self, on_block, script: list[bytes]) -> None:  # type: ignore[no-untyped-def]
        self.on_block = on_block
        self.script = script
        self.started = False
        self.stopped = False
        self.closed = False

    def start(self) -> None:
        self.started = True
        for block in self.script:
            self.on_block(block)

    def stop(self) -> None:
        self.stopped = True

    def close(self) -> None:
        self.closed = True


class FakeMicrophone:
    """Fábrica de streams que guarda as chamadas; `script` são os blocos que o 'microfone' emite."""

    def __init__(self, script: list[bytes] | None = None, fail: bool = False) -> None:
        self.script = script or []
        self.fail = fail
        self.opened = 0
        self.streams: list[FakeStream] = []

    def __call__(self, on_block):  # type: ignore[no-untyped-def]
        self.opened += 1
        if self.fail:
            raise OSError("sem dispositivo de entrada")
        stream = FakeStream(on_block, self.script)
        self.streams.append(stream)
        return stream


def test_microphone_not_opened_before_explicit_start() -> None:
    mic = FakeMicrophone()
    MicrophoneCapture(stream_factory=mic)
    assert mic.opened == 0


def test_start_opens_stream_and_stop_returns_recorded_audio() -> None:
    mic = FakeMicrophone(script=[pcm(1000), pcm(-1000)])
    capture = MicrophoneCapture(stream_factory=mic)

    capture.start()
    assert capture.listening
    data = capture.stop()

    assert data == pcm(1000) + pcm(-1000)
    assert len(data) == 2 * BLOCK_FRAMES * 2  # dois blocos de int16
    stream = mic.streams[0]
    assert stream.started and stream.stopped and stream.closed
    assert not capture.listening


def test_blocks_arriving_after_stop_are_ignored() -> None:
    streams: list[FakeStream] = []

    def factory(on_block):  # type: ignore[no-untyped-def]
        stream = FakeStream(on_block, [])
        streams.append(stream)
        return stream

    capture = MicrophoneCapture(stream_factory=factory)
    capture.start()
    late_block = streams[0].on_block
    assert capture.stop() == b""
    late_block(pcm(900))  # driver atrasado entregando o último bloco
    capture.start()
    assert capture.stop() == b""


def test_second_start_does_not_open_another_stream() -> None:
    mic = FakeMicrophone(script=[pcm(500)])
    capture = MicrophoneCapture(stream_factory=mic)
    capture.start()
    capture.start()
    assert mic.opened == 1


def test_stop_without_start_returns_empty_audio() -> None:
    capture = MicrophoneCapture(stream_factory=FakeMicrophone())
    assert capture.stop() == b""


def test_each_capture_starts_with_an_empty_buffer() -> None:
    mic = FakeMicrophone(script=[pcm(700)])
    capture = MicrophoneCapture(stream_factory=mic)
    capture.start()
    capture.stop()
    capture.start()
    assert capture.stop() == pcm(700)


def test_amplitude_is_emitted_for_each_block_and_stays_between_0_and_1() -> None:
    values: list[float] = []
    mic = FakeMicrophone(script=[pcm(0), pcm(300), pcm(32767)])
    capture = MicrophoneCapture(stream_factory=mic, on_amplitude=values.append)
    capture.start()
    capture.stop()

    assert len(values) == 3
    assert values[0] == 0.0
    assert 0.0 < values[1] < 1.0
    assert values[2] == 1.0
    assert all(0.0 <= v <= 1.0 for v in values)


def test_block_amplitude_of_silence_and_of_full_scale() -> None:
    assert block_amplitude(pcm(0)) == 0.0
    assert block_amplitude(b"") == 0.0
    assert block_amplitude(pcm(-32768)) == 1.0


def test_microphone_failure_raises_microphone_error_and_stays_closed() -> None:
    capture = MicrophoneCapture(stream_factory=FakeMicrophone(fail=True))
    with pytest.raises(MicrophoneError, match="sem dispositivo"):
        capture.start()
    assert not capture.listening


def test_recording_is_capped_to_max_seconds() -> None:
    blocks_needed = SAMPLE_RATE * 2 * MAX_SECONDS // (BLOCK_FRAMES * 2) + 10
    mic = FakeMicrophone(script=[pcm(100)] * blocks_needed)
    capture = MicrophoneCapture(stream_factory=mic)
    capture.start()
    data = capture.stop()
    assert len(data) <= SAMPLE_RATE * 2 * MAX_SECONDS + BLOCK_FRAMES * 2


def test_importing_capture_does_not_load_sounddevice() -> None:
    code = "import sys, jarbas.voice.capture; print('sounddevice' in sys.modules)"
    result = subprocess.run(  # noqa: S603 - comando fixo, sem entrada do usuário
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == "False"


def test_voice_capture_toggles_listening_and_emits_audio(qtbot: QtBot) -> None:
    mic = FakeMicrophone(script=[pcm(800)])
    voice = VoiceCapture(stream_factory=mic)
    finished: list[bytes] = []
    voice.captureFinished.connect(finished.append)

    with qtbot.waitSignal(voice.listeningChanged):
        voice.startListening()
    assert voice.listening
    with qtbot.waitSignal(voice.captureFinished):
        voice.stopListening()

    assert not voice.listening
    assert finished == [pcm(800)]


def test_voice_capture_reports_error_when_microphone_fails(qtbot: QtBot) -> None:
    voice = VoiceCapture(stream_factory=FakeMicrophone(fail=True))
    with qtbot.waitSignal(voice.errorChanged):
        voice.startListening()
    assert not voice.listening
    assert "microfone" in voice.error


def test_voice_capture_stop_without_start_is_a_no_op(qtbot: QtBot) -> None:
    mic = FakeMicrophone()
    voice = VoiceCapture(stream_factory=mic)
    voice.stopListening()
    assert mic.opened == 0


def test_talk_key_maps_to_qt_function_key(qtbot: QtBot) -> None:
    from PySide6.QtCore import Qt

    assert VoiceCapture(talk_key="F4").talkKey == Qt.Key.Key_F4.value
    assert VoiceCapture(talk_key="F12").talkKey == Qt.Key.Key_F12.value
    assert VoiceCapture(talk_key="F9").talkKeyName == "F9"


class PortAudioLikeError(Exception):
    """Como o `sounddevice.PortAudioError`: herda de Exception, não de OSError."""


class StreamThatFailsToStart(FakeStream):
    def start(self) -> None:
        raise PortAudioLikeError("Error querying device -1")


def test_portaudio_error_becomes_microphone_error_and_closes_the_stream() -> None:
    streams: list[StreamThatFailsToStart] = []

    def factory(on_block):  # type: ignore[no-untyped-def]
        stream = StreamThatFailsToStart(on_block, [])
        streams.append(stream)
        return stream

    capture = MicrophoneCapture(stream_factory=factory)
    with pytest.raises(MicrophoneError, match="device -1"):
        capture.start()
    assert not capture.listening
    assert streams[0].closed
