"""Fala→texto com modelo simulado: nenhum modelo real é carregado nem baixado."""

import asyncio
import threading
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from jarbas.voice.stt import (
    LANGUAGE,
    ModelMissingError,
    TranscriptionError,
    WhisperTranscriber,
    pcm_to_float,
)


class _Seg:
    def __init__(self, text: str) -> None:
        self.text = text


class FakeModel:
    def __init__(self, texts: list[str] | None = None, error: Exception | None = None) -> None:
        self.texts = texts if texts is not None else [" bom ", "dia "]
        self.error = error
        self.calls: list[dict[str, Any]] = []
        self.threads: list[int] = []

    def transcribe(self, audio: Any, **kwargs: Any) -> tuple[list[_Seg], None]:
        self.threads.append(threading.get_ident())
        self.calls.append({"samples": len(audio), "dtype": str(audio.dtype), **kwargs})
        if self.error is not None:
            raise self.error
        return [_Seg(t) for t in self.texts], None


class FakeFactory:
    """Simula `WhisperModel`: guarda os pedidos de carga e devolve um modelo falso."""

    def __init__(self, model: FakeModel | None = None, missing: bool = False) -> None:
        self.model = model or FakeModel()
        self.missing = missing
        self.loads: list[tuple[str, Path, bool]] = []

    def __call__(self, size: str, models_dir: Path, local_only: bool) -> FakeModel:
        self.loads.append((size, models_dir, local_only))
        if self.missing:
            raise OSError("modelo não está no cache local")
        return self.model


def _pcm(values: list[int]) -> bytes:
    return np.array(values, dtype="<i2").tobytes()


def test_transcribes_pt_br_and_joins_segments(tmp_path: Path) -> None:
    factory = FakeFactory()
    stt = WhisperTranscriber(tmp_path, model_factory=factory)

    text = asyncio.run(stt.transcribe(_pcm([0] * 1600)))

    assert text == "bom dia"
    assert factory.model.calls[0]["language"] == LANGUAGE == "pt"
    assert factory.model.calls[0]["samples"] == 1600


def test_empty_audio_returns_empty_text_without_loading_model(tmp_path: Path) -> None:
    factory = FakeFactory()
    stt = WhisperTranscriber(tmp_path, model_factory=factory)
    assert asyncio.run(stt.transcribe(b"")) == ""
    assert factory.loads == []


def test_model_is_loaded_once_and_only_from_local_files(tmp_path: Path) -> None:
    factory = FakeFactory()
    stt = WhisperTranscriber(tmp_path, model_size="base", model_factory=factory)

    asyncio.run(stt.transcribe(_pcm([1] * 100)))
    asyncio.run(stt.transcribe(_pcm([1] * 100)))

    assert factory.loads == [("base", tmp_path, True)]


def test_missing_model_raises_with_download_instruction_and_never_downloads(
    tmp_path: Path,
) -> None:
    factory = FakeFactory(missing=True)
    stt = WhisperTranscriber(tmp_path, model_factory=factory)

    with pytest.raises(ModelMissingError, match="download_model"):
        asyncio.run(stt.transcribe(_pcm([1] * 100)))
    # Só tentou carregar do disco; nunca pediu download.
    assert factory.loads == [("small", tmp_path, True)]


def test_transcription_runs_outside_the_calling_thread(tmp_path: Path) -> None:
    model = FakeModel()
    stt = WhisperTranscriber(tmp_path, model_factory=FakeFactory(model))

    asyncio.run(stt.transcribe(_pcm([1] * 100)))

    assert model.threads and model.threads[0] != threading.get_ident()


def test_engine_failure_becomes_transcription_error(tmp_path: Path) -> None:
    model = FakeModel(error=RuntimeError("arquivo corrompido"))
    stt = WhisperTranscriber(tmp_path, model_factory=FakeFactory(model))

    with pytest.raises(TranscriptionError, match="arquivo corrompido"):
        asyncio.run(stt.transcribe(_pcm([1] * 100)))


def test_silence_or_no_speech_gives_empty_text(tmp_path: Path) -> None:
    stt = WhisperTranscriber(tmp_path, model_factory=FakeFactory(FakeModel(texts=[])))
    assert asyncio.run(stt.transcribe(_pcm([0] * 1600))) == ""


def test_pcm_to_float_scales_to_unit_range() -> None:
    samples = pcm_to_float(_pcm([0, 16384, -32768]))
    assert samples.dtype == np.float32
    assert samples[0] == 0.0
    assert samples[1] == pytest.approx(0.5)
    assert samples[2] == pytest.approx(-1.0)


def test_pcm_to_float_ignores_a_trailing_odd_byte() -> None:
    assert len(pcm_to_float(_pcm([1, 2]) + b"\x07")) == 2
