"""Vozes Piper pt-BR: catálogo fechado, download explícito e backend de fala.

Os modelos (~60 MB cada) ficam em `<pasta de dados>/models/piper`, fora do repositório, e só
são baixados quando o usuário clica em "Baixar" nas configurações. A fala nunca baixa nada.

O download vem de uma revisão fixa do repositório `rhasspy/piper-voices` no Hugging Face, e cada
arquivo é conferido pelo SHA-256 antes de ser usado: arquivo diferente do esperado é descartado.

Licenças: o pacote `piper-tts` é GPL-3.0; as vozes faber, cadu e jeff são CC0; a edresson é
CC BY 4.0 e exige crédito, mostrado na tela de configurações.
"""

import hashlib
import os
import urllib.request
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, BinaryIO, Protocol

from jarbas.voice.capture import block_amplitude
from jarbas.voice.visemes import timeline, viseme_at

# Revisão fixa do repositório de vozes: o mesmo endereço sempre entrega os mesmos arquivos.
PIPER_REVISION = "b955d4c0b44d917ff51af8cd5710545f874ccc54"
PIPER_BASE_URL = f"https://huggingface.co/rhasspy/piper-voices/resolve/{PIPER_REVISION}"
PIPER_DIRNAME = "piper"
DOWNLOAD_TIMEOUT = 30  # segundos sem resposta antes de desistir
CHUNK_BYTES = 1 << 16
PLAYBACK_BLOCK_SECONDS = 0.05  # bloco tocado por vez; a boca do rosto segue cada bloco


class VoiceDownloadError(Exception):
    """Falha ao baixar ou conferir os arquivos de uma voz."""


@dataclass(frozen=True)
class PiperVoiceInfo:
    id: str
    label: str
    quality: str
    model_sha256: str
    config_sha256: str
    license: str
    credit: str = ""

    @property
    def stem(self) -> str:
        return f"pt_BR-{self.id}-{self.quality}"

    @property
    def remote_dir(self) -> str:
        return f"{PIPER_BASE_URL}/pt/pt_BR/{self.id}/{self.quality}"


# Lista fechada: só estas vozes podem ser baixadas e usadas.
PIPER_VOICES: tuple[PiperVoiceInfo, ...] = (
    PiperVoiceInfo(
        id="faber",
        label="Faber",
        quality="medium",
        model_sha256="75e913eb463db0b6ac7ddf68d3e4c9ac19ace36dc3b710a81039b448352b8ffc",
        config_sha256="6b6801319e5a70aa4d75c63343515f55d1cd671ecd1ac511586bc16216812261",
        license="CC0",
    ),
    PiperVoiceInfo(
        id="cadu",
        label="Cadu",
        quality="medium",
        model_sha256="d5a662e3f606d5a49dd29ba9ce90c304ae45dd9543f8b0c773bcb0de282499de",
        config_sha256="28c27ae86debf5e304176c5be533bbb3a483e456f42272eeb7dbfede48dae741",
        license="CC0",
    ),
    PiperVoiceInfo(
        id="jeff",
        label="Jeff",
        quality="medium",
        model_sha256="82ddcdb01a0342f078bd89ce2815eda27185818d15e15f06fb9a72ac3bce94e1",
        config_sha256="8dc6e33760a02bc217ae83f8a8ede973c08b0e46c240f48f7f9fb9f0dbe45e0b",
        license="CC0",
    ),
    PiperVoiceInfo(
        id="edresson",
        label="Edresson",
        quality="low",
        model_sha256="de4cecee38b30bb1a6378a337af605d59f0c377df702c6a6752870db8991cd84",
        config_sha256="f138992d2e777d1e3aa0bbb14c2d324307b0f342c1bcf20978765b3bea506c56",
        license="CC BY 4.0",
        credit="Voz treinada com o TTS-Portuguese-Corpus, de Edresson Casanova (CC BY 4.0).",
    ),
)
PIPER_VOICE_IDS: tuple[str, ...] = tuple(voice.id for voice in PIPER_VOICES)


def piper_voice(voice_id: str) -> PiperVoiceInfo:
    """Voz do catálogo pelo id; id fora da lista fechada é recusado."""
    for voice in PIPER_VOICES:
        if voice.id == voice_id:
            return voice
    raise KeyError(f"voz Piper desconhecida: {voice_id!r}")


def model_path(models_dir: Path, voice: PiperVoiceInfo) -> Path:
    return models_dir / PIPER_DIRNAME / f"{voice.stem}.onnx"


def config_path(models_dir: Path, voice: PiperVoiceInfo) -> Path:
    return models_dir / PIPER_DIRNAME / f"{voice.stem}.onnx.json"


def is_downloaded(models_dir: Path, voice: PiperVoiceInfo) -> bool:
    """A voz está pronta quando o modelo e a configuração estão na pasta."""
    return model_path(models_dir, voice).is_file() and config_path(models_dir, voice).is_file()


Opener = Callable[[str], BinaryIO]


def _default_opener(url: str) -> BinaryIO:
    if not url.startswith("https://huggingface.co/"):
        raise VoiceDownloadError(f"endereço fora do repositório de vozes: {url}")
    response: BinaryIO = urllib.request.urlopen(url, timeout=DOWNLOAD_TIMEOUT)  # noqa: S310
    return response


def download_voice(voice_id: str, models_dir: Path, opener: Opener | None = None) -> None:
    """Baixa o modelo e a configuração da voz e confere o SHA-256 de cada um.

    Chamada só pelo botão "Baixar". Arquivo com hash diferente é apagado e vira erro.
    """
    voice = piper_voice(voice_id)
    open_url = opener or _default_opener
    files = (
        (f"{voice.stem}.onnx.json", config_path(models_dir, voice), voice.config_sha256),
        (f"{voice.stem}.onnx", model_path(models_dir, voice), voice.model_sha256),
    )
    for name, target, expected in files:
        _download_file(open_url, f"{voice.remote_dir}/{name}", target, expected)


def _download_file(open_url: Opener, url: str, target: Path, expected_sha256: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    digest = hashlib.sha256()
    try:
        with open_url(url) as response, partial.open("wb") as out:
            for chunk in iter(lambda: response.read(CHUNK_BYTES), b""):
                digest.update(chunk)
                out.write(chunk)
    except VoiceDownloadError:
        partial.unlink(missing_ok=True)
        raise
    except Exception as exc:  # rede, disco: tudo vira erro de download, sem arquivo pela metade
        partial.unlink(missing_ok=True)
        raise VoiceDownloadError(f"Não consegui baixar {target.name}: {exc}") from exc
    if digest.hexdigest() != expected_sha256:
        partial.unlink(missing_ok=True)
        raise VoiceDownloadError(f"{target.name} veio diferente do esperado e foi descartado")
    os.replace(partial, target)


class AudioOutput(Protocol):
    """Saída de som: toca blocos PCM int16 mono, bloqueando até cada um ser entregue."""

    def write(self, block: bytes) -> None: ...

    def close(self) -> None: ...


OutputFactory = Callable[[int], AudioOutput]
# Any: o piper-tts não tem tipos estáveis para o modelo carregado (PiperVoice).
VoiceLoader = Callable[[Path, Path], Any]


class _SoundDeviceOutput:
    def __init__(self, sample_rate: int) -> None:
        import sounddevice  # importação tardia: no Linux de CI não há PortAudio

        self._stream = sounddevice.RawOutputStream(
            samplerate=sample_rate, channels=1, dtype="int16"
        )
        self._stream.start()

    def write(self, block: bytes) -> None:
        self._stream.write(block)

    def close(self) -> None:
        self._stream.stop()
        self._stream.close()


def _default_loader(model: Path, config: Path) -> Any:  # Any: PiperVoice, importado tarde
    from piper_tts import PiperVoice  # importação tardia: carrega o onnxruntime

    # include_alignments: a Piper passa a dizer quanto áudio cada fonema ocupa, para o anel de
    # voz do rosto formar cada som. Sem o pacote onnx, ela só avisa e fala normalmente.
    return PiperVoice.load(model, config_path=config, include_alignments=True)


class PiperBackend:
    """Fala com uma voz Piper já baixada. A boca do rosto segue o volume real do áudio."""

    def __init__(
        self,
        models_dir: Path,
        voice_id: str,
        loader: VoiceLoader | None = None,
        output_factory: OutputFactory | None = None,
    ) -> None:
        self._voice = piper_voice(voice_id)
        self._models_dir = models_dir
        self._loader = loader or _default_loader
        self._output_factory: OutputFactory = output_factory or _SoundDeviceOutput
        self._model: Any = None  # Any: PiperVoice carregado na primeira fala

    @property
    def voice_id(self) -> str:
        return self._voice.id

    def _load(self) -> Any:  # Any: PiperVoice
        if self._model is None:
            self._model = self._loader(
                model_path(self._models_dir, self._voice),
                config_path(self._models_dir, self._voice),
            )
        return self._model

    def speak(
        self,
        text: str,
        on_word: Callable[[float], None],
        on_viseme: Callable[[str], None] | None = None,
    ) -> None:
        """Toca a fala. `on_word` recebe o volume de cada bloco; `on_viseme`, o formato de boca
        do fonema que soa no meio do bloco, quando a voz informa os fonemas."""
        model = self._load()
        output: AudioOutput | None = None
        shown = ""
        try:
            for chunk in model.synthesize(text, include_alignments=True):
                pcm: bytes = chunk.audio_int16_bytes
                if output is None:
                    output = self._output_factory(int(chunk.sample_rate))
                block_samples = max(1, int(chunk.sample_rate * PLAYBACK_BLOCK_SECONDS))
                alignments = getattr(chunk, "phoneme_alignments", None)
                spans = timeline(alignments) if alignments else None
                for index, block in enumerate(_blocks(pcm, block_samples * 2)):
                    if on_viseme is not None and spans is not None:
                        middle = index * block_samples + len(block) // 4
                        current = viseme_at(spans, middle)
                        if current != shown:
                            shown = current
                            on_viseme(current)
                    on_word(block_amplitude(block))
                    output.write(block)
        finally:
            if output is not None:
                output.close()
            if on_viseme is not None and shown:
                on_viseme("")


def _blocks(pcm: bytes, size: int) -> Iterator[bytes]:
    for start in range(0, len(pcm), size):
        yield pcm[start : start + size]
