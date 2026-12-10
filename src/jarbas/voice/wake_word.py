"""Palavra de ativação "Jarbas" com Vosk e gramática fechada (modo mãos livres).

Opcional e desligado por padrão: só roda com `voice_activation = "wake_word"` na configuração.
Com ele ligado, o microfone fica aberto e o áudio passa por um reconhecedor que só conhece a
palavra "jarbas". Nada é gravado em disco nem enviado à rede: os blocos ficam na memória e são
descartados enquanto a palavra não aparece.

Depois da palavra, a fala seguinte é gravada até um silêncio curto (ou até o limite de tempo) e
entregue pelo mesmo sinal `captureFinished` do botão Falar.
"""

import asyncio
import json
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from PySide6.QtCore import Property, QObject, Signal, Slot

from jarbas.voice.capture import (
    BLOCK_FRAMES,
    SAMPLE_RATE,
    InputStream,
    StreamFactory,
    _default_stream_factory,
    block_amplitude,
    close_quietly,
)

WAKE_WORD = "jarbas"
GRAMMAR = json.dumps([WAKE_WORD, "[unk]"])
VOSK_MODEL_DIRNAME = "vosk-model-small-pt-0.3"
VOSK_MODEL_URL = "https://alphacephei.com/vosk/models/vosk-model-small-pt-0.3.zip"
SILENCE_LEVEL = 0.05  # amplitude abaixo disto conta como silêncio
SILENCE_SECONDS = 1.2  # silêncio que encerra a fala depois da palavra
NO_SPEECH_SECONDS = 5.0  # sem fala depois da palavra: desiste
MAX_COMMAND_SECONDS = 15.0
_BLOCK_SECONDS = BLOCK_FRAMES / SAMPLE_RATE


class WakeWordModelMissing(Exception):
    """O modelo do Vosk não está baixado."""


class Recognizer(Protocol):
    def AcceptWaveform(self, data: bytes) -> bool: ...  # nomes da API do Vosk

    def Result(self) -> str: ...

    def PartialResult(self) -> str: ...

    def Reset(self) -> None: ...


RecognizerFactory = Callable[[], Recognizer]


def vosk_recognizer_factory(model_dir: Path) -> RecognizerFactory:
    """Fábrica do reconhecedor do Vosk restrito à palavra "jarbas". Não baixa nada."""

    def factory() -> Recognizer:
        if not model_dir.is_dir():
            raise WakeWordModelMissing(
                f"Modelo do Vosk não encontrado em {model_dir}. Baixe {VOSK_MODEL_URL} "
                f"e descompacte em {model_dir.parent}."
            )
        import vosk  # importação tardia: só no modo mãos livres

        vosk.SetLogLevel(-1)
        model = vosk.Model(str(model_dir))
        return vosk.KaldiRecognizer(model, SAMPLE_RATE, GRAMMAR)  # type: ignore[no-any-return]

    return factory


class WakeWordDetector:
    """Recebe blocos de áudio e diz quando a palavra "jarbas" foi ouvida."""

    def __init__(self, recognizer: Recognizer) -> None:
        self._recognizer = recognizer

    def feed(self, block: bytes) -> bool:
        if self._recognizer.AcceptWaveform(block):
            text = json.loads(self._recognizer.Result()).get("text", "")
        else:
            text = json.loads(self._recognizer.PartialResult()).get("partial", "")
        if WAKE_WORD in str(text).split():
            self._recognizer.Reset()
            return True
        return False


class _Utterance:
    """Fala depois da palavra: grava até o silêncio, a falta de fala ou o limite de tempo."""

    def __init__(self) -> None:
        self.blocks: list[bytes] = []
        self.elapsed = 0.0
        self.silence = 0.0
        self.heard_speech = False

    def add(self, block: bytes) -> bool:
        """Guarda o bloco; devolve True quando a fala terminou."""
        self.blocks.append(block)
        self.elapsed += _BLOCK_SECONDS
        if block_amplitude(block) >= SILENCE_LEVEL:
            self.heard_speech = True
            self.silence = 0.0
        else:
            self.silence += _BLOCK_SECONDS
        if self.elapsed >= MAX_COMMAND_SECONDS:
            return True
        if not self.heard_speech:
            return self.elapsed >= NO_SPEECH_SECONDS
        return self.silence >= SILENCE_SECONDS


class WakeWordListener(QObject):
    """Modo mãos livres: microfone aberto, espera "Jarbas" e entrega a fala seguinte."""

    activeChanged = Signal()
    listeningChanged = Signal()
    errorChanged = Signal()
    # Emitidos na thread de áudio; as ligações com a tela são enfileiradas pelo Qt.
    wakeDetected = Signal()
    amplitudeChanged = Signal(float)
    captureFinished = Signal(object)
    _listeningArrived = Signal(bool)

    def __init__(
        self,
        recognizer_factory: RecognizerFactory,
        stream_factory: StreamFactory | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._recognizer_factory = recognizer_factory
        self._stream_factory: StreamFactory = stream_factory or _default_stream_factory
        self._stream: InputStream | None = None
        self._detector: WakeWordDetector | None = None
        self._utterance: _Utterance | None = None
        self._lock = threading.Lock()
        self._error = ""
        self._listening = False
        self._listeningArrived.connect(self._set_listening)

    @Property(bool, notify=activeChanged)
    def active(self) -> bool:
        """Microfone aberto esperando a palavra (indicador visível na tela)."""
        return self._stream is not None

    @Property(bool, notify=listeningChanged)
    def listening(self) -> bool:
        """Gravando a fala depois da palavra."""
        return self._listening

    @Property(str, notify=errorChanged)
    def error(self) -> str:
        return self._error

    async def start(self) -> None:
        """Carrega o modelo fora da thread da interface e abre o microfone."""
        if self._stream is not None:
            return
        try:
            recognizer = await asyncio.to_thread(self._recognizer_factory)
        except (WakeWordModelMissing, OSError) as exc:
            self._set_error(str(exc))
            return
        self._detector = WakeWordDetector(recognizer)
        stream: InputStream | None = None
        try:
            stream = self._stream_factory(self._on_block)
            stream.start()
        except Exception as exc:  # PortAudioError (sem microfone) não herda de OSError
            close_quietly(stream)
            self._set_error(f"Não consegui abrir o microfone: {exc}")
            return
        self._stream = stream
        self._set_error("")
        self.activeChanged.emit()

    @Slot()
    def stop(self) -> None:
        stream = self._stream
        if stream is None:
            return
        self._stream = None
        with self._lock:
            self._utterance = None
        try:
            stream.stop()
        finally:
            stream.close()
        self._set_listening(False)
        self.activeChanged.emit()

    def _on_block(self, block: bytes) -> None:
        # Thread de áudio: detecta a palavra ou grava a fala seguinte.
        finished: bytes | None = None
        detected = False
        with self._lock:
            if self._utterance is None:
                if self._detector is not None and self._detector.feed(block):
                    self._utterance = _Utterance()
                    detected = True
            else:
                if self._utterance.add(block):
                    utterance = self._utterance
                    self._utterance = None
                    finished = b"".join(utterance.blocks) if utterance.heard_speech else b""
        if detected:
            self.wakeDetected.emit()
            self._listeningArrived.emit(True)
        elif self._utterance is not None:
            self.amplitudeChanged.emit(block_amplitude(block))
        if finished is not None:
            self._listeningArrived.emit(False)
            self.amplitudeChanged.emit(0.0)
            if finished:
                self.captureFinished.emit(finished)

    def _set_listening(self, value: bool) -> None:
        if self._listening != value:
            self._listening = value
            self.listeningChanged.emit()

    def _set_error(self, value: str) -> None:
        if self._error != value:
            self._error = value
            self.errorChanged.emit()
