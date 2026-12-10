"""Integração com as vozes Piper reais: só roda com os modelos em `models/piper`.

Não baixa nada e não toca som: a saída de áudio é simulada.
"""

import hashlib
from pathlib import Path

import pytest

from jarbas.voice.piper_voices import (
    PIPER_VOICES,
    PiperBackend,
    PiperVoiceInfo,
    config_path,
    is_downloaded,
    model_path,
    piper_voice,
)

ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = ROOT / "models"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


@pytest.mark.model
@pytest.mark.parametrize("info", PIPER_VOICES, ids=lambda v: v.id)
def test_downloaded_files_match_the_pinned_hashes(info: PiperVoiceInfo) -> None:
    if not is_downloaded(MODELS_DIR, info):
        pytest.skip(f"voz {info.id} não baixada em models/piper")
    assert _sha256(model_path(MODELS_DIR, info)) == info.model_sha256
    assert _sha256(config_path(MODELS_DIR, info)) == info.config_sha256


class _SilentOutput:
    def __init__(self, rate: int) -> None:
        self.rate = rate
        self.size = 0

    def write(self, block: bytes) -> None:
        self.size += len(block)

    def close(self) -> None:
        pass


@pytest.mark.model
@pytest.mark.skipif(not is_downloaded(MODELS_DIR, piper_voice("faber")), reason="faber não baixada")
def test_real_faber_voice_produces_audio_and_moves_the_mouth() -> None:
    outputs: list[_SilentOutput] = []

    def output(rate: int) -> _SilentOutput:
        outputs.append(_SilentOutput(rate))
        return outputs[-1]

    backend = PiperBackend(MODELS_DIR, "faber", output_factory=output)
    levels: list[float] = []
    backend.speak("Bom dia, senhor.", levels.append)

    assert outputs and outputs[0].rate == 22050
    assert outputs[0].size > 22050  # mais de meio segundo de fala (int16)
    assert max(levels) > 0.1
