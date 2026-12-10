"""Regras de animação do rosto: estados, amplitude, pulso, onda e abertura da boca.

Tudo aqui é função pura (sem Qt), para ser testado com tempo simulado.
"""

import math
from typing import Literal

FaceState = Literal["idle", "thinking", "speaking"]
STATES: tuple[FaceState, ...] = ("idle", "thinking", "speaking")

IDLE_PERIOD_S = 4.0
THINKING_PERIOD_S = 1.5
WAVE_CYCLES_ACROSS_FACE = 2.0
TRANSITION_S = 0.3
# Em `thinking` a chuva cai até esta vez mais rápido que em `idle`.
THINKING_SPEEDUP = 1.8
# Abertura máxima da boca (relativa: 1 = a sombra da boca na maior altura).
MAX_MOUTH_OPEN = 1.0


def is_valid_state(value: str) -> bool:
    return value in STATES


def clamp_amplitude(value: float) -> float:
    """Amplitude é um valor de 0 a 1; fora disso é limitada."""
    if math.isnan(value):
        return 0.0
    return min(1.0, max(0.0, value))


def idle_pulse(t: float) -> float:
    """Pulso lento de brilho, de 0 a 1."""
    return 0.5 + 0.5 * math.sin(2 * math.pi * t / IDLE_PERIOD_S)


def thinking_wave(x: float, t: float) -> float:
    """Onda de brilho que percorre o rosto no sentido horizontal, de 0 a 1."""
    phase = 2 * math.pi * (WAVE_CYCLES_ACROSS_FACE * x - t / THINKING_PERIOD_S)
    return 0.5 + 0.5 * math.sin(phase)


def ramp_towards(current: float, target: float, dt: float) -> float:
    """Aproxima `current` de `target` em TRANSITION_S, sem passar do alvo."""
    if TRANSITION_S <= 0:
        return target
    step = dt / TRANSITION_S
    if current < target:
        return min(target, current + step)
    return max(target, current - step)


def rain_speed(thinking_weight: float) -> float:
    """Multiplicador da velocidade da chuva: 1 em `idle`, maior enquanto pensa."""
    return 1.0 + (THINKING_SPEEDUP - 1.0) * thinking_weight


def mouth_opening(amplitude: float) -> float:
    """Abertura da boca, de 0 a 1, proporcional à amplitude (0 fecha)."""
    return MAX_MOUTH_OPEN * clamp_amplitude(amplitude)
