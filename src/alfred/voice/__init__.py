"""Fala (TTS) do Alfred em pt-BR: backend SAPI do Windows, desligável pelo usuário (F6-T06)."""

from alfred.voice.tts import ErroFala, MotorSapi, TTSSapi, preparar_texto

__all__ = ["ErroFala", "MotorSapi", "TTSSapi", "preparar_texto"]
