"""Motores do Alfred: presets de configuração (Gemini ativo, Claude desligado)."""

from alfred.engines.presets import (
    PRESETS,
    ErroChaveAusente,
    ErroPreset,
    MotorResolvido,
    Preset,
    criar_motor_nuvem,
    preparar_ambiente,
    resolver,
)

__all__ = [
    "PRESETS",
    "ErroChaveAusente",
    "ErroPreset",
    "MotorResolvido",
    "Preset",
    "criar_motor_nuvem",
    "preparar_ambiente",
    "resolver",
]
