"""Regras de animação do rosto: estados, amplitude, pulso, ondas e abertura da boca.

Tudo aqui é função pura (sem Qt), para ser testado com tempo simulado.
"""

import math
from typing import Literal

from jarbas.ui.face.graph import FACE_HEIGHT, MOUTH_CENTER, MOUTH_HALF_HEIGHT, FaceNode

FaceState = Literal["idle", "thinking", "speaking"]
STATES: tuple[FaceState, ...] = ("idle", "thinking", "speaking")

IDLE_PERIOD_S = 4.0
THINKING_PERIOD_S = 1.5
WAVE_CYCLES_ACROSS_FACE = 2.0
TRANSITION_S = 0.3
MOUTH_CENTER_Y = MOUTH_CENTER / FACE_HEIGHT
MOUTH_HALF_HEIGHT_NORM = MOUTH_HALF_HEIGHT / FACE_HEIGHT
MAX_MOUTH_OPEN = 0.04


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
    """Onda que percorre as conexões no sentido horizontal, de 0 a 1."""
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


def mouth_offset(node: FaceNode, amplitude: float) -> float:
    """Deslocamento vertical de um nó da boca. Nós acima do centro sobem, abaixo descem.

    Nós fora da boca ficam parados. Com amplitude 0, a boca está fechada.
    """
    if node.group != "mouth":
        return 0.0
    side = (node.y - MOUTH_CENTER_Y) / MOUTH_HALF_HEIGHT_NORM
    return side * MAX_MOUTH_OPEN * clamp_amplitude(amplitude)
