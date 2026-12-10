"""Motor falso para testes: respostas e erros configurados de antemão."""

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field

from jarbas.engines.base import (
    EngineEvent,
    EngineUnavailable,
    Message,
    ToolSpec,
)

# Cada item do roteiro é uma lista de eventos ou um erro a ser levantado.
Script = Sequence[EngineEvent] | Exception


@dataclass
class FakeEngine:
    """Motor que responde com o roteiro dado, na ordem, e guarda as chamadas recebidas."""

    name: str = "fake"
    script: list[Script] = field(default_factory=list)
    calls: list[list[Message]] = field(default_factory=list)

    async def reply(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
    ) -> AsyncIterator[EngineEvent]:
        self.calls.append(list(messages))
        if not self.script:
            raise EngineUnavailable("FakeEngine sem respostas configuradas")
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        for event in item:
            yield event
