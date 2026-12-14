"""Voz do Alfred em pt-BR: fala (SAPI, desligável) e escuta (faster-whisper local)."""

from alfred.voice.stt import ErroEscuta, entrada_de_voz, limpar_transcricao, transcrever
from alfred.voice.tts import ErroFala, MotorSapi, TTSSapi, preparar_texto

__all__ = [
    "ErroEscuta",
    "ErroFala",
    "MotorSapi",
    "TTSSapi",
    "entrada_de_voz",
    "limpar_transcricao",
    "preparar_texto",
    "transcrever",
]
