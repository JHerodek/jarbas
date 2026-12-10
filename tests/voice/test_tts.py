"""Texto→fala com backend simulado: nenhuma voz real é usada."""

import asyncio
import threading
import time
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from jarbas.config import WINDOWS_VOICE
from jarbas.voice.piper_voices import config_path, model_path, piper_voice
from jarbas.voice.tts import (
    FLAT_AMPLITUDE,
    WORD_AMPLITUDE,
    Pyttsx3Backend,
    Speaker,
    SpeechError,
    VoiceSelector,
)


class FakeBackend:
    """Backend simulado: uma chamada `on_word` por palavra e registra as falas."""

    def __init__(self, words: int = 2, error: Exception | None = None) -> None:
        self.words = words
        self.error = error
        self.spoken: list[str] = []
        self.threads: list[int] = []
        self.active = 0
        self.max_active = 0

    def speak(self, text: str, on_word: Callable[[], None], on_viseme: Any = None) -> None:
        self.threads.append(threading.get_ident())
        self.active += 1
        self.max_active = max(self.max_active, self.active)
        try:
            self.spoken.append(text)
            for _ in range(self.words):
                on_word()
                time.sleep(0.01)
            if self.error is not None:
                raise self.error
        finally:
            self.active -= 1


def test_speaks_the_text_and_emits_amplitude_for_each_word() -> None:
    backend = FakeBackend(words=2)
    values: list[float] = []
    speaker = Speaker(backend=backend, on_amplitude=values.append)

    asyncio.run(speaker.say("Bom dia, senhor."))

    assert backend.spoken == ["Bom dia, senhor."]
    assert values == [FLAT_AMPLITUDE, WORD_AMPLITUDE, WORD_AMPLITUDE, 0.0]
    speaker.shutdown()


def test_empty_text_is_not_spoken() -> None:
    backend = FakeBackend()
    speaker = Speaker(backend=backend)
    asyncio.run(speaker.say("   "))
    assert backend.spoken == []
    speaker.shutdown()


def test_speech_runs_outside_the_calling_thread() -> None:
    backend = FakeBackend()
    speaker = Speaker(backend=backend)
    asyncio.run(speaker.say("oi"))
    assert backend.threads and backend.threads[0] != threading.get_ident()
    speaker.shutdown()


def test_queued_speeches_never_overlap() -> None:
    backend = FakeBackend(words=3)
    speaker = Speaker(backend=backend)

    async def both() -> None:
        await asyncio.gather(speaker.say("primeira"), speaker.say("segunda"))

    asyncio.run(both())

    assert backend.spoken == ["primeira", "segunda"]
    assert backend.max_active == 1
    speaker.shutdown()


def test_backend_failure_becomes_speech_error_and_amplitude_returns_to_zero() -> None:
    backend = FakeBackend(words=1, error=RuntimeError("sem voz instalada"))
    values: list[float] = []
    speaker = Speaker(backend=backend, on_amplitude=values.append)

    with pytest.raises(SpeechError, match="sem voz instalada"):
        asyncio.run(speaker.say("olá"))

    assert values[-1] == 0.0
    speaker.shutdown()


class FakeVoice:
    def __init__(self, voice_id: str, name: str, languages: list[bytes]) -> None:
        self.id = voice_id
        self.name = name
        self.languages = languages


class FakeEngine:
    def __init__(self, voices: list[FakeVoice]) -> None:
        self.voices = voices
        self.properties: dict[str, Any] = {}
        self.said: list[str] = []
        self.handlers: dict[str, Callable[..., None]] = {}

    def getProperty(self, name: str) -> Any:
        return self.voices if name == "voices" else self.properties.get(name)

    def setProperty(self, name: str, value: Any) -> None:
        self.properties[name] = value

    def connect(self, event: str, handler: Callable[..., None]) -> None:
        self.handlers[event] = handler

    def say(self, text: str) -> None:
        self.said.append(text)

    def runAndWait(self) -> None:
        self.handlers["started-word"]("oi", 0, 2)


def test_pyttsx3_backend_picks_installed_pt_br_voice() -> None:
    engine = FakeEngine(
        [
            FakeVoice("TTS_MS_EN-US_ZIRA", "Zira", [b"en_US"]),
            FakeVoice("TTS_MS_PT-BR_MARIA", "Maria", [b"pt_BR"]),
        ]
    )
    backend = Pyttsx3Backend(engine_factory=lambda: engine)
    seen: list[str] = []

    backend.speak("oi", lambda: seen.append("palavra"))

    assert engine.properties["voice"] == "TTS_MS_PT-BR_MARIA"
    assert backend.pt_br_voice == "Maria"
    assert seen == ["palavra"]
    assert engine.said == ["oi"]


def test_pyttsx3_backend_reports_when_no_pt_br_voice_is_installed() -> None:
    engine = FakeEngine([FakeVoice("TTS_MS_EN-US_ZIRA", "Zira", [b"en_US"])])
    backend = Pyttsx3Backend(engine_factory=lambda: engine)

    backend.speak("hello", lambda: None)

    assert backend.pt_br_voice is None
    assert "voice" not in engine.properties


def test_pyttsx3_engine_is_created_lazily() -> None:
    created: list[SimpleNamespace] = []

    def factory() -> FakeEngine:
        engine = FakeEngine([])
        created.append(SimpleNamespace(engine=engine))
        return engine

    backend = Pyttsx3Backend(engine_factory=factory)
    assert created == []
    backend.speak("oi", lambda: None)
    assert len(created) == 1


class _RecordingBackend:
    def __init__(self, name: str, level: float | None = None) -> None:
        self.name = name
        self.level = level
        self.spoken: list[str] = []

    def speak(self, text: str, on_word: Any, on_viseme: Any = None) -> None:
        self.spoken.append(text)
        if self.level is None:
            on_word()
        else:
            on_word(self.level)


def _download(models_dir: Path, voice_id: str) -> None:
    voice = piper_voice(voice_id)
    model_path(models_dir, voice).parent.mkdir(parents=True, exist_ok=True)
    model_path(models_dir, voice).write_bytes(b"modelo")
    config_path(models_dir, voice).write_bytes(b"{}")


def _selector(models_dir: Path, voice: str) -> tuple[VoiceSelector, _RecordingBackend, list[str]]:
    windows = _RecordingBackend("windows")
    created: list[str] = []

    def piper(path: Path, voice_id: str) -> _RecordingBackend:
        created.append(voice_id)
        return _RecordingBackend(voice_id, level=0.3)

    return VoiceSelector(models_dir, voice, fallback=windows, piper_factory=piper), windows, created


def test_selector_falls_back_to_windows_voice_when_piper_is_not_downloaded(
    tmp_path: Path,
) -> None:
    selector, windows, created = _selector(tmp_path, "faber")

    assert selector.resolve()[0] == WINDOWS_VOICE
    selector.speak("oi", lambda level=WORD_AMPLITUDE: None)
    assert windows.spoken == ["oi"] and created == []


def test_selector_uses_downloaded_piper_voice_and_follows_changes(tmp_path: Path) -> None:
    _download(tmp_path, "faber")
    _download(tmp_path, "cadu")
    selector, windows, created = _selector(tmp_path, "faber")

    assert selector.resolve()[0] == "faber"
    selector.voice = "cadu"
    assert selector.resolve()[0] == "cadu"
    selector.voice = WINDOWS_VOICE
    assert selector.resolve()[1] is windows
    selector.voice = "cadu"
    selector.resolve()
    assert created == ["faber", "cadu"]  # cada voz é carregada uma vez só


def test_speaker_passes_audio_level_and_one_time_voice(tmp_path: Path) -> None:
    _download(tmp_path, "jeff")
    selector, windows, _created = _selector(tmp_path, WINDOWS_VOICE)
    values: list[float] = []
    speaker = Speaker(backend=selector, on_amplitude=values.append)

    asyncio.run(speaker.say("amostra", voice="jeff"))
    asyncio.run(speaker.say("normal"))

    assert values[:3] == [FLAT_AMPLITUDE, 0.3, 0.0]  # nível vindo do áudio Piper
    assert values[3:] == [FLAT_AMPLITUDE, WORD_AMPLITUDE, 0.0]
    assert windows.spoken == ["normal"]
    assert selector.voice == WINDOWS_VOICE  # "Ouvir" não troca a voz salva
    speaker.shutdown()
