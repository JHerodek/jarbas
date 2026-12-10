"""Integração com o Vosk real: só roda com o modelo baixado em `models/`.

O áudio de `tests/fixtures/jarbas_que_horas.pcm` foi gerado com a voz Piper "cadu" (CC0).
"""

from pathlib import Path

import pytest

from jarbas.voice.capture import BLOCK_FRAMES
from jarbas.voice.wake_word import VOSK_MODEL_DIRNAME, WakeWordDetector, vosk_recognizer_factory

ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = ROOT / "models" / VOSK_MODEL_DIRNAME
FIXTURES = ROOT / "tests" / "fixtures"


def _detects(path: Path) -> bool:
    detector = WakeWordDetector(vosk_recognizer_factory(MODEL_DIR)())
    data = path.read_bytes()
    step = BLOCK_FRAMES * 2
    return any(detector.feed(data[i : i + step]) for i in range(0, len(data), step))


@pytest.mark.model
@pytest.mark.skipif(not MODEL_DIR.is_dir(), reason="modelo do Vosk não baixado em models/")
def test_real_vosk_hears_jarbas_and_ignores_other_speech() -> None:
    assert _detects(FIXTURES / "jarbas_que_horas.pcm")
    assert not _detects(FIXTURES / "bom_dia.pcm")
