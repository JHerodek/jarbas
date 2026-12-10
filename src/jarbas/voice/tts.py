"""Texto→fala local com pyttsx3 (vozes instaladas no sistema). Nada é enviado à rede.

A fala roda numa única thread dedicada, fora da thread da interface: o motor do pyttsx3 não é
seguro para uso simultâneo, então as falas saem em fila, uma de cada vez.

A amplitude para o rosto não vem do áudio (o pyttsx3 não entrega o sinal). Ela é uma
aproximação pelo ritmo das palavras: um pulso por palavra, `0` ao terminar. Quando o backend não
avisa as palavras, a boca fica meio aberta durante a fala inteira.
"""

import asyncio
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Protocol

AmplitudeCallback = Callable[[float], None]

WORD_AMPLITUDE = 0.8  # pulso da boca em cada palavra
FLAT_AMPLITUDE = 0.5  # boca meio aberta quando o backend não avisa as palavras
PT_BR_MARKERS = ("pt_br", "pt-br", "brazil", "brasil", "portuguese")


class SpeechError(Exception):
    """Falha ao falar a resposta."""


class SpeechBackend(Protocol):
    """Fala um texto e chama `on_word` ao começar cada palavra. Bloqueia até terminar."""

    def speak(self, text: str, on_word: Callable[[], None]) -> None: ...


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

    def speak(self, text: str, on_word: Callable[[], None]) -> None:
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


class Speaker:
    """Fala textos em fila, numa thread própria, e emite a amplitude para o rosto."""

    def __init__(
        self,
        backend: SpeechBackend | None = None,
        on_amplitude: AmplitudeCallback | None = None,
    ) -> None:
        self._backend: SpeechBackend = backend or Pyttsx3Backend()
        self._on_amplitude = on_amplitude
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="jarbas-tts")

    def bind_amplitude(self, callback: AmplitudeCallback) -> None:
        """Define quem recebe a amplitude. Roda na thread de fala: o receptor troca de thread."""
        self._on_amplitude = callback

    async def say(self, text: str) -> None:
        """Fala `text` e volta quando terminar. Não bloqueia a interface."""
        text = text.strip()
        if not text:
            return
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(self._executor, self._speak_blocking, text)

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _speak_blocking(self, text: str) -> None:
        # Roda na thread de fala. Nunca toca em widget Qt: só chama o callback de amplitude.
        self._emit(FLAT_AMPLITUDE)
        try:
            self._backend.speak(text, lambda: self._emit(WORD_AMPLITUDE))
        except SpeechError:
            raise
        except Exception as exc:  # qualquer falha do backend vira SpeechError
            raise SpeechError(f"Não consegui falar a resposta: {exc}") from exc
        finally:
            self._emit(0.0)

    def _emit(self, value: float) -> None:
        if self._on_amplitude is not None:
            self._on_amplitude(value)
