"""Interface comum dos motores de IA.

Nenhum módulo fora de `jarbas.engines` importa o SDK de um motor. Claude e Gemini
implementam este mesmo Protocol e recebem as mesmas ferramentas do registro.
"""

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol


@dataclass(frozen=True)
class Message:
    """Uma mensagem da conversa enviada ao motor."""

    role: Literal["user", "assistant"]
    content: str


@dataclass(frozen=True)
class ToolSpec:
    """Descrição de uma ferramenta do registro, na forma que o motor entende."""

    name: str
    description: str
    # Esquema JSON dos parâmetros: estrutura livre definida pelo registro de ferramentas.
    parameters: dict[str, Any]


@dataclass(frozen=True)
class TextDelta:
    """Pedaço de texto da resposta, em streaming."""

    text: str


@dataclass(frozen=True)
class ToolCall:
    """O motor pediu a execução de uma ferramenta."""

    name: str
    # Argumentos vindos do motor, validados depois pelo registro de ferramentas.
    arguments: dict[str, Any]


@dataclass(frozen=True)
class Done:
    """Fim da resposta."""


EngineEvent = TextDelta | ToolCall | Done


class EngineError(Exception):
    """Falha genérica de um motor."""


class EngineQuotaExceeded(EngineError):
    """O motor esgotou a cota (limite de uso ou HTTP 429). Dispara a troca automática."""


class EngineUnavailable(EngineError):
    """O motor não responde ou não está configurado."""


class Engine(Protocol):
    """Contrato de um motor. Implementações são geradores assíncronos."""

    name: str

    def reply(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
    ) -> AsyncIterator[EngineEvent]:
        """Gera os eventos da resposta: texto parcial, chamada de ferramenta e fim."""
        ...
