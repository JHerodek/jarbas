"""Integração com o Whisper real: só roda com o modelo baixado e um áudio de `tests/fixtures/`.

Não entra no teste padrão: sem modelo em `models/`, a tarefa é pulada, nunca baixada.
"""

import asyncio
from pathlib import Path

import pytest

from jarbas.voice.stt import DEFAULT_MODEL_SIZE, WhisperTranscriber

ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = ROOT / "models"
FIXTURE = ROOT / "tests" / "fixtures" / "bom_dia.pcm"  # PCM int16 mono, 16 kHz, fala em pt-BR


def _model_installed() -> bool:
    return MODELS_DIR.is_dir() and any(MODELS_DIR.iterdir())


@pytest.mark.model
@pytest.mark.skipif(not _model_installed(), reason="modelo não baixado em models/")
@pytest.mark.skipif(not FIXTURE.exists(), reason="áudio de tests/fixtures/ ainda não gravado")
def test_real_model_transcribes_short_portuguese_clip() -> None:
    stt = WhisperTranscriber(MODELS_DIR, model_size=DEFAULT_MODEL_SIZE)
    text = asyncio.run(stt.transcribe(FIXTURE.read_bytes())).lower()
    assert "bom dia" in text
