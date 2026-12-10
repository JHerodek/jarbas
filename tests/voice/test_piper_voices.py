"""Vozes Piper: catálogo fechado, download conferido por SHA-256 e fala com áudio simulado.

Nada aqui usa a rede, o modelo real ou a placa de som: o download e a saída são simulados.
"""

import array
import hashlib
import io
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from jarbas.config import TTS_VOICES, WINDOWS_VOICE
from jarbas.voice import piper_voices
from jarbas.voice.piper_voices import (
    PIPER_REVISION,
    PIPER_VOICE_IDS,
    PIPER_VOICES,
    PiperBackend,
    VoiceDownloadError,
    config_path,
    download_voice,
    is_downloaded,
    model_path,
    piper_voice,
)


def test_catalog_matches_the_voices_accepted_by_the_config() -> None:
    assert (*PIPER_VOICE_IDS, WINDOWS_VOICE) == TTS_VOICES
    assert len(PIPER_REVISION) == 40  # commit fixo, nunca "main"


def test_only_the_cc_by_voice_carries_a_credit() -> None:
    credited = {v.id for v in PIPER_VOICES if v.credit}
    assert credited == {"edresson"}
    assert all(v.license in ("CC0", "CC BY 4.0") for v in PIPER_VOICES)


def test_unknown_voice_is_refused() -> None:
    with pytest.raises(KeyError):
        piper_voice("qualquer")
    with pytest.raises(KeyError):
        download_voice("../../etc", Path("."), opener=lambda url: io.BytesIO(b""))


class _FakeHub:
    """Servidor simulado: devolve um conteúdo por nome de arquivo e registra os endereços."""

    def __init__(self, files: dict[str, bytes]) -> None:
        self.files = files
        self.urls: list[str] = []

    def __call__(self, url: str) -> io.BytesIO:
        self.urls.append(url)
        return io.BytesIO(self.files[url.rsplit("/", 1)[1]])


def _patched_hashes(monkeypatch: pytest.MonkeyPatch, model: bytes, config: bytes) -> None:
    voice = piper_voice("faber")
    fake = piper_voices.PiperVoiceInfo(
        id=voice.id,
        label=voice.label,
        quality=voice.quality,
        model_sha256=hashlib.sha256(model).hexdigest(),
        config_sha256=hashlib.sha256(config).hexdigest(),
        license=voice.license,
    )
    monkeypatch.setattr(piper_voices, "PIPER_VOICES", (fake, *PIPER_VOICES[1:]))


def test_download_saves_files_that_match_the_hash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _patched_hashes(monkeypatch, b"modelo", b"{}")
    voice = piper_voice("faber")
    hub = _FakeHub({f"{voice.stem}.onnx": b"modelo", f"{voice.stem}.onnx.json": b"{}"})

    download_voice("faber", tmp_path, opener=hub)

    assert model_path(tmp_path, voice).read_bytes() == b"modelo"
    assert config_path(tmp_path, voice).read_bytes() == b"{}"
    assert is_downloaded(tmp_path, voice)
    assert all(PIPER_REVISION in url and "/pt/pt_BR/faber/medium/" in url for url in hub.urls)


def test_download_with_wrong_hash_leaves_nothing_behind(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _patched_hashes(monkeypatch, b"modelo", b"{}")
    voice = piper_voice("faber")
    hub = _FakeHub({f"{voice.stem}.onnx": b"adulterado", f"{voice.stem}.onnx.json": b"{}"})

    with pytest.raises(VoiceDownloadError):
        download_voice("faber", tmp_path, opener=hub)

    assert not model_path(tmp_path, voice).exists()
    assert not is_downloaded(tmp_path, voice)
    assert not list((tmp_path / "piper").glob("*.part"))


def test_network_failure_becomes_download_error(tmp_path: Path) -> None:
    def broken(url: str) -> io.BytesIO:
        raise OSError("sem rede")

    with pytest.raises(VoiceDownloadError):
        download_voice("cadu", tmp_path, opener=broken)
    assert not list((tmp_path / "piper").glob("*.part"))


def test_default_opener_refuses_other_hosts() -> None:
    with pytest.raises(VoiceDownloadError):
        piper_voices._default_opener("https://exemplo.com/voz.onnx")


class _FakeModel:
    """Modelo simulado: duas frases, cada uma com 0,1 s de áudio a 16 kHz."""

    def __init__(self) -> None:
        self.texts: list[str] = []

    def synthesize(self, text: str, include_alignments: bool = False) -> list[Any]:
        self.texts.append(text)
        loud = array.array("h", [8000] * 1600).tobytes()
        quiet = array.array("h", [0] * 1600).tobytes()
        return [
            SimpleNamespace(sample_rate=16000, audio_int16_bytes=loud),
            SimpleNamespace(sample_rate=16000, audio_int16_bytes=quiet),
        ]


class _FakeOutput:
    def __init__(self, rate: int) -> None:
        self.rate = rate
        self.written: list[bytes] = []
        self.closed = False

    def write(self, block: bytes) -> None:
        self.written.append(block)

    def close(self) -> None:
        self.closed = True


def test_piper_backend_plays_all_audio_and_follows_its_volume(tmp_path: Path) -> None:
    model = _FakeModel()
    loaded: list[tuple[Path, Path]] = []
    outputs: list[_FakeOutput] = []

    def loader(model_file: Path, config_file: Path) -> _FakeModel:
        loaded.append((model_file, config_file))
        return model

    def output(rate: int) -> _FakeOutput:
        outputs.append(_FakeOutput(rate))
        return outputs[-1]

    backend = PiperBackend(tmp_path, "faber", loader=loader, output_factory=output)
    levels: list[float] = []
    backend.speak("Bom dia. Tudo certo.", levels.append)
    backend.speak("De novo.", levels.append)

    assert model.texts == ["Bom dia. Tudo certo.", "De novo."]
    assert len(loaded) == 1  # o modelo é carregado uma vez só
    assert loaded[0][0].name == "pt_BR-faber-medium.onnx"
    assert outputs[0].rate == 16000 and outputs[0].closed
    expected = b"".join(chunk.audio_int16_bytes for chunk in _FakeModel().synthesize(""))
    assert b"".join(outputs[0].written) == expected
    assert max(levels) > 0.5 and min(levels) == 0.0  # a boca abre no som e fecha no silêncio


class _AlignedModel:
    """Modelo simulado que informa os fonemas: "ma" com 0,1 s de "m" e 0,1 s de "a" a 16 kHz."""

    def synthesize(self, text: str, include_alignments: bool = False) -> list[Any]:
        assert include_alignments
        audio = array.array("h", [8000] * 3200).tobytes()
        alignments = [
            SimpleNamespace(phoneme="m", num_samples=1600),
            SimpleNamespace(phoneme="a", num_samples=1600),
        ]
        return [
            SimpleNamespace(
                sample_rate=16000, audio_int16_bytes=audio, phoneme_alignments=alignments
            )
        ]


def test_piper_backend_sends_the_mouth_shape_of_each_phoneme(tmp_path: Path) -> None:
    backend = PiperBackend(
        tmp_path,
        "faber",
        loader=lambda _model, _config: _AlignedModel(),
        output_factory=_FakeOutput,
    )
    shapes: list[str] = []

    backend.speak("ma", lambda _level: None, shapes.append)

    assert shapes == ["closed", "open", ""]  # m fecha, a abre, e a boca para no fim


def test_piper_backend_without_phonemes_sends_no_mouth_shape(tmp_path: Path) -> None:
    backend = PiperBackend(
        tmp_path, "faber", loader=lambda _model, _config: _FakeModel(), output_factory=_FakeOutput
    )
    shapes: list[str] = []

    backend.speak("oi", lambda _level: None, shapes.append)

    assert shapes == []
