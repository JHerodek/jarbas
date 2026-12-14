"""Registro único das extensões do Alfred sobre o OpenJarvis.

Todo registro (motores, conectores, ferramentas, canais) acontece nesta função,
para que fique fácil saber o que foi estendido. Hoje registra o motor
Foundry Local (offline).
"""

from __future__ import annotations

from openjarvis.core.registry import EngineRegistry

from alfred.engines.foundry import FoundryEngine

NOME_MOTOR_FOUNDRY = "foundry"


def registrar_extensoes() -> tuple[str, ...]:
    """Registra as extensões do Alfred e devolve os nomes registrados."""
    try:
        EngineRegistry.get(NOME_MOTOR_FOUNDRY)
    except KeyError:
        # register_value recusa chave repetida, e a aplicação pode montar o app mais de uma vez.
        EngineRegistry.register_value(NOME_MOTOR_FOUNDRY, FoundryEngine)
    return (NOME_MOTOR_FOUNDRY,)
