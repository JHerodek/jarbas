"""Captura do microfone para a voz: buffer em memória, amplitude e controle por botão ou atalho.

O áudio nunca vai para disco: fica num buffer em memória até a transcrição (F4-T03), e o
microfone só abre depois de um `start()` explícito (push-to-talk). A biblioteca `sounddevice`
só é importada quando a captura começa de verdade, porque precisa da PortAudio instalada e a
importação não pode derrubar a abertura do app.
"""

import array
import contextlib
import math
import sys
import threading
from collections.abc import Callable
from typing import Any, Protocol

from PySide6.QtCore import Property, QObject, Qt, Signal, Slot

SAMPLE_RATE = 16_000  # Hz; é o que o Whisper espera
CHANNELS = 1
BLOCK_FRAMES = 800  # 50 ms a 16 kHz
MAX_SECONDS = 120  # limite de segurança: botão preso não enche a memória
PEAK = 32768.0  # amplitude máxima de PCM int16
# Fala normal tem RMS de cerca de 0,02 a 0,2 do máximo; o ganho deixa a boca visível.
AMPLITUDE_GAIN = 5.0


class MicrophoneError(Exception):
    """Microfone indisponível ou sem permissão."""


class InputStream(Protocol):
    def start(self) -> None: ...

    def stop(self) -> None: ...

    def close(self) -> None: ...


BlockCallback = Callable[[bytes], None]
StreamFactory = Callable[[BlockCallback], InputStream]


def _default_stream_factory(on_block: BlockCallback) -> InputStream:
    import sounddevice  # importação tardia: precisa da PortAudio

    def callback(indata: Any, frames: int, time: Any, status: Any) -> None:
        on_block(bytes(indata))

    return sounddevice.RawInputStream(  # type: ignore[no-any-return]
        samplerate=SAMPLE_RATE,
        blocksize=BLOCK_FRAMES,
        channels=CHANNELS,
        dtype="int16",
        callback=callback,
    )


def block_amplitude(block: bytes) -> float:
    """Amplitude de um bloco PCM int16 mono, de 0 a 1 (RMS com ganho, limitado)."""
    samples = array.array("h")
    samples.frombytes(block[: len(block) - len(block) % 2])
    if sys.byteorder == "big":
        samples.byteswap()
    if not samples:
        return 0.0
    mean_square = sum(s * s for s in samples) / len(samples)
    rms = math.sqrt(mean_square) / PEAK
    return min(1.0, rms * AMPLITUDE_GAIN)


class MicrophoneCapture:
    """Grava blocos de áudio em memória entre `start()` e `stop()`. Sem Qt."""

    def __init__(
        self,
        stream_factory: StreamFactory | None = None,
        on_amplitude: Callable[[float], None] | None = None,
    ) -> None:
        self._factory: StreamFactory = stream_factory or _default_stream_factory
        self._on_amplitude = on_amplitude
        self._stream: InputStream | None = None
        self._lock = threading.Lock()
        self._blocks: list[bytes] = []
        self._size = 0
        self._recording = False

    @property
    def listening(self) -> bool:
        return self._stream is not None

    def start(self) -> None:
        """Abre o microfone e começa a gravar. Sem efeito se já estiver gravando."""
        if self._stream is not None:
            return
        # Liga a gravação antes de abrir: o driver pode entregar blocos logo no start().
        with self._lock:
            self._blocks = []
            self._size = 0
            self._recording = True
        stream: InputStream | None = None
        try:
            stream = self._factory(self._on_block)
            stream.start()
        except Exception as exc:  # PortAudioError (sem microfone) não herda de OSError
            with self._lock:
                self._recording = False
            close_quietly(stream)
            raise MicrophoneError(f"Não consegui abrir o microfone: {exc}") from exc
        self._stream = stream

    def stop(self) -> bytes:
        """Fecha o microfone e devolve o áudio gravado (PCM int16 mono, 16 kHz)."""
        stream = self._stream
        if stream is None:
            return b""
        self._stream = None
        with self._lock:
            self._recording = False
        try:
            stream.stop()
        finally:
            stream.close()
        with self._lock:
            data = b"".join(self._blocks)
            self._blocks = []
            self._size = 0
        return data

    def _on_block(self, block: bytes) -> None:
        # Roda na thread de áudio: só guarda e calcula a amplitude.
        with self._lock:
            if not self._recording:
                return
            if self._size < SAMPLE_RATE * 2 * MAX_SECONDS:
                self._blocks.append(block)
                self._size += len(block)
        if self._on_amplitude is not None:
            self._on_amplitude(block_amplitude(block))


class VoiceCapture(QObject):
    """Ponte para a tela: `startListening`/`stopListening` vêm do botão e do atalho (QML)."""

    listeningChanged = Signal()
    errorChanged = Signal()
    # A amplitude é emitida pela thread de áudio; a ligação é enfileirada para a thread Qt.
    amplitudeChanged = Signal(float)
    # Áudio pronto ao soltar o botão. Quem transcreve (F4-T03) conecta aqui.
    captureFinished = Signal(object)

    def __init__(
        self,
        stream_factory: StreamFactory | None = None,
        parent: QObject | None = None,
        talk_key: str = "F4",
    ) -> None:
        super().__init__(parent)
        self._capture = MicrophoneCapture(stream_factory, on_amplitude=self.amplitudeChanged.emit)
        self._error = ""
        self._talk_key = talk_key

    @Property(int, constant=True)
    def talkKey(self) -> int:
        """Código Qt da tecla de push-to-talk (F1 a F12, da configuração)."""
        return int(Qt.Key.Key_F1.value) + int(self._talk_key[1:]) - 1

    @Property(str, constant=True)
    def talkKeyName(self) -> str:
        return self._talk_key

    @Property(bool, notify=listeningChanged)
    def listening(self) -> bool:
        return self._capture.listening

    @Property(str, notify=errorChanged)
    def error(self) -> str:
        """Motivo da última falha ao abrir o microfone (vazio quando não há falha)."""
        return self._error

    @Slot()
    def startListening(self) -> None:
        if self._capture.listening:
            return
        try:
            self._capture.start()
        except MicrophoneError as exc:
            self._set_error(str(exc))
            return
        self._set_error("")
        self.listeningChanged.emit()

    @Slot()
    def stopListening(self) -> None:
        if not self._capture.listening:
            return
        data = self._capture.stop()
        self.listeningChanged.emit()
        self.amplitudeChanged.emit(0.0)
        self.captureFinished.emit(data)

    def _set_error(self, value: str) -> None:
        if self._error != value:
            self._error = value
            self.errorChanged.emit()

    def shutdown(self) -> None:
        """Fecha o microfone se estiver aberto (usado ao sair do app)."""
        self.stopListening()


def close_quietly(stream: InputStream | None) -> None:
    """Fecha um stream que abriu mas falhou no `start()`, sem esconder o erro original."""
    if stream is None:
        return
    # O erro que importa é o da abertura; o do fechamento é descartado.
    with contextlib.suppress(Exception):
        stream.close()
