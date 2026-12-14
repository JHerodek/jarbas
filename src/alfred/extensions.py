"""Registro único das extensões do Alfred sobre o OpenJarvis.

Todo registro (motores, conectores, ferramentas, canais) acontece nesta função,
para que fique fácil saber o que foi estendido. Hoje registra o motor
Foundry Local (offline).
"""

from __future__ import annotations

from openjarvis.core.registry import ConnectorRegistry, EngineRegistry

from alfred.connectors.outlook_web import CONNECTOR_ID as ID_OUTLOOK_WEB
from alfred.connectors.outlook_web import OutlookWebConnector
from alfred.connectors.teams_web import CONNECTOR_ID as ID_TEAMS_WEB
from alfred.connectors.teams_web import TeamsWebConnector
from alfred.engines.foundry import FoundryEngine

NOME_MOTOR_FOUNDRY = "foundry"


def registrar_extensoes() -> tuple[str, ...]:
    """Registra as extensões do Alfred e devolve os nomes registrados."""
    try:
        EngineRegistry.get(NOME_MOTOR_FOUNDRY)
    except KeyError:
        # register_value recusa chave repetida, e a aplicação pode montar o app mais de uma vez.
        EngineRegistry.register_value(NOME_MOTOR_FOUNDRY, FoundryEngine)
    try:
        ConnectorRegistry.get(ID_OUTLOOK_WEB)
    except KeyError:
        ConnectorRegistry.register_value(ID_OUTLOOK_WEB, OutlookWebConnector)
    try:
        ConnectorRegistry.get(ID_TEAMS_WEB)
    except KeyError:
        ConnectorRegistry.register_value(ID_TEAMS_WEB, TeamsWebConnector)
    return (NOME_MOTOR_FOUNDRY, ID_OUTLOOK_WEB, ID_TEAMS_WEB)
