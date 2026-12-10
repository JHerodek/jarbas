"""Texto→fala local: vozes Piper baixadas ou a voz do Windows (pyttsx3). Nada vai à rede.

`VoiceSelector` usa a voz Piper escolhida nas configurações quando o modelo já está na pasta;
sem o modelo, fala com a voz do Windows, para o Jarbas nunca ficar mudo.

A fala roda numa única thread dedicada, fora da thread da interface: o motor do pyttsx3 não é
seguro para uso simultâneo, então as falas saem em fila, uma de cada vez.

Com a voz Piper, a amplitude para o rosto vem do volume do próprio áudio. Com o pyttsx3, que
não entrega o sinal, ela é uma aproximação pelo ritmo das palavras: um pulso por palavra, `0` ao
terminar. Quando o backend não avisa as palavras, a boca fica meio aberta durante a fala inteira.
"""

import asyncio
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Protocol

from jarbas.config import WINDOWS_VOICE
from jarbas.voice.piper_voices import PIPER_VOICE_IDS, PiperBackend, is_downloaded, piper_voice

AmplitudeCallback = Callable[[float], None]
# Formato de boca do fonema que está soando (ver voice/visemes.py); "" ao fim da fala.
VisemeCallback = Callable[[str], None]

WORD_AMPLITUDE = 0.8  # pulso da boca em cada palavra
FLAT_AMPLITUDE = 0.5  # boca meio aberta quando o backend não avisa as palavras
PT_BR_MARKERS = ("pt_br", "pt-br", "brazil", "brasil", "portuguese")


class SpeechError(Exception):
    """Falha ao falar a resposta."""


class WordCallback(Protocol):
    """Avisa um pulso da boca; sem `level`, usa o pulso padrão de uma palavra."""

    def __call__(self, level: float = WORD_AMPLITUDE) -> None: ...


class SpeechBackend(Protocol):
    """Fala um texto e chama `on_word` a cada palavra ou bloco de áudio. Bloqueia até terminar.

    `on_viseme` recebe o formato de boca de cada fonema, se o backend souber os fonemas.
    """

    def speak(
        self, text: str, on_word: WordCallback, on_viseme: VisemeCallback | None = None
    ) -> None: ...


def _default_engine_factory() -> Any:
    import pyttsx3  # importação tardia: no Windows usa SAPI5

    return pyttsx3.init()


class Pyttsx3Backend:
    """Backend do pyttsx3. Escolhe uma voz pt-BR instalada, se houver."""

    def __init__(self, engine_factory: Callable[[], Any] | None = None) -> None:
        self._engine_factory = engine_factory or _default_engine_factory
        self._engine: Any = None
        self._on_word: Callable[[], None] | None = None
        self.pt_br_voice: str | None = None  # None: nenhuma voz pt-BR instalada

    def _ensure_engine(self) -> Any:
        if self._engine is None:
            engine = self._engine_factory()
            self.pt_br_voice = _pick_pt_br_voice(engine)
            engine.connect("started-word", self._word_started)
            self._engine = engine
        return self._engine

    def _word_started(self, name: str, location: int, length: int) -> None:
        if self._on_word is not None:
            self._on_word()

    def speak(
        self,
        text: str,
        on_word: Callable[[], None],
        on_viseme: VisemeCallback | None = None,  # a voz do Windows não informa fonemas
    ) -> None:
        engine = self._ensure_engine()
        self._on_word = on_word
        engine.say(text)
        engine.runAndWait()
        self._on_word = None


def _pick_pt_br_voice(engine: Any) -> str | None:
    """Define a primeira voz pt-BR da lista e devolve o nome; sem voz pt-BR, não muda nada."""
    for voice in engine.getProperty("voices") or []:
        fields = " ".join(str(part).lower() for part in (voice.id, voice.name, *_languages(voice)))
        if any(marker in fields for marker in PT_BR_MARKERS):
            engine.setProperty("voice", voice.id)
            return str(voice.name)
    return None


def _languages(voice: Any) -> list[str]:
    languages = getattr(voice, "languages", None) or []
    return [
        item.decode("utf-8", "ignore") if isinstance(item, bytes) else str(item)
        for item in languages
    ]


PiperFactory = Callable[[Path, str], SpeechBackend]


class VoiceSelector:
    """Backend que fala com a voz escolhida: Piper, se baixada; senão, a voz do Windows.

    `voice` pode mudar a qualquer momento pela tela; a troca vale a partir da próxima fala.
    """

    def __init__(
        self,
        models_dir: Path,
        voice: str,
        fallback: SpeechBackend | None = None,
        piper_factory: PiperFactory | None = None,
    ) -> None:
        self._models_dir = models_dir
        self.voice = voice
        self._fallback: SpeechBackend = fallback or Pyttsx3Backend()
        self._piper_factory: PiperFactory = piper_factory or PiperBackend
        self._piper: dict[str, SpeechBackend] = {}  # só usado na thread de fala

    def resolve(self, voice: str | None = None) -> tuple[str, SpeechBackend]:
        """Voz que vai falar de fato e o backend dela."""
        wanted = voice if voice is not None else self.voice
        if wanted in PIPER_VOICE_IDS and is_downloaded(self._models_dir, piper_voice(wanted)):
            if wanted not in self._piper:
                self._piper[wanted] = self._piper_factory(self._models_dir, wanted)
            return wanted, self._piper[wanted]
        return WINDOWS_VOICE, self._fallback

    def speak(
        self, text: str, on_word: WordCallback, on_viseme: VisemeCallback | None = None
    ) -> None:
        self.resolve()[1].speak(text, on_word, on_viseme)


class Speaker:
    """Fala textos em fila, numa thread própria, e emite a amplitude para o rosto."""

    def __init__(
        self,
        backend: SpeechBackend | None = None,
        on_amplitude: AmplitudeCallback | None = None,
    ) -> None:
        self._backend: SpeechBackend = backend or Pyttsx3Backend()
        self._on_amplitude = on_amplitude
        self._on_viseme: VisemeCallback | None = None
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="jarbas-tts")

    def bind_amplitude(self, callback: AmplitudeCallback) -> None:
        """Define quem recebe a amplitude. Roda na thread de fala: o receptor troca de thread."""
        self._on_amplitude = callback

    def bind_viseme(self, callback: VisemeCallback) -> None:
        """Define quem recebe o formato de boca. Roda na thread de fala, como a amplitude."""
        self._on_viseme = callback

    async def say(self, text: str, voice: str | None = None) -> None:
        """Fala `text` e volta quando terminar. Não bloqueia a interface.

        `voice` fala só esta vez com outra voz (o botão "Ouvir" das configurações).
        """
        text = text.strip()
        if not text:
            return
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(self._executor, self._speak_blocking, text, voice)

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _speak_blocking(self, text: str, voice: str | None = None) -> None:
        # Roda na thread de fala. Nunca toca em widget Qt: só chama o callback de amplitude.
        self._emit(FLAT_AMPLITUDE)
        try:
            backend = self._backend
            if voice is not None and isinstance(backend, VoiceSelector):
                backend = backend.resolve(voice)[1]
            backend.speak(text, self._word, self._on_viseme)
        except SpeechError:
            raise
        except Exception as exc:  # qualquer falha do backend vira SpeechError
            raise SpeechError(f"Não consegui falar a resposta: {exc}") from exc
        finally:
            self._emit(0.0)
            # Pela mesma thread dos formatos de boca: o "fim" chega depois do último formato.
            if self._on_viseme is not None:
                self._on_viseme("")

    def _word(self, level: float = WORD_AMPLITUDE) -> None:
        self._emit(level)

    def _emit(self, value: float) -> None:
        if self._on_amplitude is not None:
            self._on_amplitude(value)
