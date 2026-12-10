"""Controlador da escolha da voz de fala nas configurações.

Lista as quatro vozes Piper e a voz do Windows, baixa a voz escolhida só quando o usuário clica
em "Baixar" (fora da thread da interface) e toca uma frase de amostra com "Ouvir".
"""

import asyncio
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

from jarbas.config import TTS_VOICES, WINDOWS_VOICE
from jarbas.voice.piper_voices import (
    PIPER_VOICE_IDS,
    PIPER_VOICES,
    VoiceDownloadError,
    download_voice,
    is_downloaded,
    piper_voice,
)

PREVIEW_TEXT = "Boa tarde. Sou o Jarbas, e esta é a minha voz."
WINDOWS_LABEL = "Voz do Windows"
DOWNLOADED = "Baixada."
NOT_DOWNLOADED = "Não baixada: até baixar, o Jarbas fala com a voz do Windows."
DOWNLOADING = "Baixando… (cerca de 60 MB)"
DOWNLOAD_DONE = "Voz baixada."
DOWNLOAD_FAILED = "Não consegui baixar a voz. Confira a internet e tente de novo."

Downloader = Callable[[str, Path], None]


class VoiceSettingsController(QObject):
    voiceChanged = Signal()
    downloadsChanged = Signal()
    messageChanged = Signal()

    def __init__(
        self,
        models_dir: Path,
        voice: str,
        on_save: Callable[[str], None],
        on_preview: Callable[[str], None] | None = None,
        downloader: Downloader | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._models_dir = models_dir
        self._voice = voice
        self._on_save = on_save
        self._on_preview = on_preview
        self._downloader: Downloader = downloader or download_voice
        self._downloading = ""
        self._message = ""
        self.last_task: asyncio.Future[None] | None = None

    @Property(list, constant=True)
    def voiceOptions(self) -> list[dict[str, str]]:
        """Vozes na ordem da tela: as Piper e, por último, a do Windows."""
        options = [
            {"id": v.id, "label": f"{v.label} (Piper, {v.license})", "credit": v.credit}
            for v in PIPER_VOICES
        ]
        options.append({"id": WINDOWS_VOICE, "label": WINDOWS_LABEL, "credit": ""})
        return options

    @Property(str, notify=voiceChanged)
    def ttsVoice(self) -> str:
        return self._voice

    @Property(list, notify=downloadsChanged)
    def downloadedVoices(self) -> list[str]:
        """Vozes prontas para uso; a do Windows não precisa de download."""
        ready = [v.id for v in PIPER_VOICES if is_downloaded(self._models_dir, v)]
        return [*ready, WINDOWS_VOICE]

    @Property(str, notify=downloadsChanged)
    def downloadingVoice(self) -> str:
        """Voz sendo baixada agora; vazio quando nenhum download está em andamento."""
        return self._downloading

    @Property(str, notify=messageChanged)
    def message(self) -> str:
        return self._message

    @Slot(str, result=str)
    def statusOf(self, voice: str) -> str:
        """Texto curto sobre a voz: baixada, baixando ou não baixada."""
        if voice == WINDOWS_VOICE or voice not in PIPER_VOICE_IDS:
            return ""
        if voice == self._downloading:
            return DOWNLOADING
        return DOWNLOADED if is_downloaded(self._models_dir, piper_voice(voice)) else NOT_DOWNLOADED

    @Slot(str)
    def saveVoice(self, voice: str) -> None:
        """Grava a voz escolhida. Id fora da lista fechada é ignorado."""
        if voice not in TTS_VOICES:
            return
        self._on_save(voice)
        if voice != self._voice:
            self._voice = voice
            self.voiceChanged.emit()

    @Slot(str)
    def previewVoice(self, voice: str) -> None:
        if voice in TTS_VOICES and self._on_preview is not None:
            self._on_preview(voice)

    @Slot(str)
    def downloadVoice(self, voice: str) -> None:
        """Baixa a voz em segundo plano. Um download por vez."""
        if voice not in PIPER_VOICE_IDS or self._downloading:
            return
        self._downloading = voice  # marca já, para um segundo clique ser ignorado
        self._set_message(DOWNLOADING)
        self.downloadsChanged.emit()
        self.last_task = asyncio.ensure_future(self._download(voice))

    async def _download(self, voice: str) -> None:
        try:
            await asyncio.to_thread(self._downloader, voice, self._models_dir)
        except (VoiceDownloadError, OSError):
            self._set_message(DOWNLOAD_FAILED)
        else:
            self._set_message(DOWNLOAD_DONE)
        finally:
            self._downloading = ""
            self.downloadsChanged.emit()

    def _set_message(self, text: str) -> None:
        if text != self._message:
            self._message = text
            self.messageChanged.emit()
