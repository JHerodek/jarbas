"""Fala→texto local com faster-whisper, em pt-BR.

O áudio fica no computador. O modelo é carregado do diretório `models/` (fora do git) e nunca
é baixado durante uma transcrição: a falta do modelo vira erro com instrução. O download só
acontece por `download_model`, chamado de forma explícita. A transcrição roda numa thread
separada (`asyncio.to_thread`), fora da thread da interface.
"""

import asyncio
import threading
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any, Protocol

import numpy as np

LANGUAGE = "pt"
DEFAULT_MODEL_SIZE = "small"
COMPUTE_TYPE = "int8"  # roda em CPU comum
SAMPLE_RATE = 16_000  # Hz; é o formato que o `capture.py` entrega
PEAK = 32768.0  # amplitude máxima de PCM int16


class TranscriptionError(Exception):
    """Falha ao transcrever o áudio."""


class ModelMissingError(TranscriptionError):
    """O modelo de transcrição não está baixado em `models/`."""


class _Segment(Protocol):
    text: str


class _Model(Protocol):
    def transcribe(
        self,
        audio: np.ndarray[Any, np.dtype[np.float32]],
        language: str | None = ...,
        beam_size: int = ...,
        vad_filter: bool = ...,
    ) -> tuple[Iterable[_Segment], Any]: ...


# (tamanho do modelo, pasta, só local?) → modelo carregado.
ModelFactory = Callable[[str, Path, bool], _Model]


def _default_model_factory(model_size: str, models_dir: Path, local_only: bool) -> _Model:
    from faster_whisper import WhisperModel  # importação tardia: pesada e só usada aqui

    return WhisperModel(  # type: ignore[no-any-return]
        model_size,
        device="cpu",
        compute_type=COMPUTE_TYPE,
        download_root=str(models_dir),
        local_files_only=local_only,
    )


def pcm_to_float(audio: bytes) -> np.ndarray[Any, np.dtype[np.float32]]:
    """PCM int16 mono → float32 entre -1 e 1, como o faster-whisper espera."""
    samples = np.frombuffer(audio[: len(audio) - len(audio) % 2], dtype="<i2")
    return samples.astype(np.float32) / PEAK


def download_model(model_size: str, models_dir: Path) -> None:
    """Baixa o modelo para `models_dir`. Chamada explícita, nunca feita durante uma transcrição."""
    _default_model_factory(model_size, models_dir, False)


class WhisperTranscriber:
    def __init__(
        self,
        models_dir: Path,
        model_size: str = DEFAULT_MODEL_SIZE,
        model_factory: ModelFactory | None = None,
    ) -> None:
        self._models_dir = models_dir
        self._model_size = model_size
        self._factory: ModelFactory = model_factory or _default_model_factory
        self._model: _Model | None = None
        self._lock = threading.Lock()

    async def transcribe(self, audio: bytes) -> str:
        """Texto da fala em `audio` (PCM int16 mono, 16 kHz). Não bloqueia a interface."""
        return await asyncio.to_thread(self.transcribe_sync, audio)

    def transcribe_sync(self, audio: bytes) -> str:
        if not audio:
            return ""
        model = self._load()
        try:
            segments, _info = model.transcribe(
                pcm_to_float(audio),
                language=LANGUAGE,
                beam_size=5,
                vad_filter=True,
            )
            text = " ".join(segment.text.strip() for segment in segments)
        except (OSError, RuntimeError, ValueError) as exc:
            raise TranscriptionError(f"Não consegui transcrever o áudio: {exc}") from exc
        return text.strip()

    def _load(self) -> _Model:
        with self._lock:
            if self._model is None:
                try:
                    self._model = self._factory(self._model_size, self._models_dir, True)
                except (OSError, ValueError) as exc:
                    raise ModelMissingError(
                        f"Modelo de voz '{self._model_size}' não encontrado em {self._models_dir}. "
                        "Baixe-o antes de usar a voz, chamando download_model("
                        f"'{self._model_size}', Path('{self._models_dir}')) de jarbas.voice.stt."
                    ) from exc
            return self._model
