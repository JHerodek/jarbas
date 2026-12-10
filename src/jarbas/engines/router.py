"""Roteador de motores: escolhe o Claude ou o Gemini conforme o modo da configuração.

- `claude`: só o Claude; sem cota, a resposta falha com mensagem clara.
- `gemini`: só o Gemini.
- `auto`: o Claude responde; se ele esgotar a cota, a resposta passa ao Gemini e o Claude
  só é tentado de novo depois de `retry_after` segundos.

A troca só acontece antes de qualquer texto ter sido entregue, para não repetir pedaços
da resposta. O histórico inteiro vai ao motor ativo a cada chamada.
"""

import time
from collections.abc import AsyncIterator, Callable, Sequence

from jarbas.config import Engine as EngineMode
from jarbas.engines.base import (
    Engine,
    EngineEvent,
    EngineQuotaExceeded,
    EngineUnavailable,
    Message,
    ToolSpec,
)

DEFAULT_RETRY_AFTER_SECONDS = 300.0


class EngineRouter:
    """Implementa `Engine` delegando ao motor certo pelo modo escolhido."""

    name = "router"

    def __init__(
        self,
        primary: Engine,
        fallback: Engine | None,
        mode: EngineMode = "auto",
        retry_after: float = DEFAULT_RETRY_AFTER_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.primary = primary
        self.fallback = fallback
        self.mode = mode
        self.retry_after = retry_after
        self._clock = clock
        self._primary_blocked_until: float | None = None
        # Nome do motor que respondeu por último; a interface usa para o indicador.
        self.last_engine: str | None = None

    def _primary_is_blocked(self) -> bool:
        if self._primary_blocked_until is None:
            return False
        if self._clock() >= self._primary_blocked_until:
            self._primary_blocked_until = None
            return False
        return True

    async def reply(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
    ) -> AsyncIterator[EngineEvent]:
        if self.mode == "gemini":
            async for event in self._only(self.fallback, "Gemini não configurado", messages, tools):
                yield event
        elif self.mode == "claude":
            async for event in self._only_primary(messages, tools):
                yield event
        else:
            async for event in self._auto(messages, tools):
                yield event

    async def _only(
        self,
        engine: Engine | None,
        missing: str,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
    ) -> AsyncIterator[EngineEvent]:
        if engine is None:
            raise EngineUnavailable(missing)
        self.last_engine = engine.name
        try:
            async for event in engine.reply(messages, tools):
                yield event
        except EngineQuotaExceeded as exc:
            raise EngineUnavailable(f"{engine.name} sem cota no momento") from exc

    async def _only_primary(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
    ) -> AsyncIterator[EngineEvent]:
        self.last_engine = self.primary.name
        try:
            async for event in self.primary.reply(messages, tools):
                yield event
        except EngineQuotaExceeded as exc:
            raise EngineUnavailable(
                f"{self.primary.name} sem cota e o modo 'claude' não troca de motor"
            ) from exc

    async def _auto(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
    ) -> AsyncIterator[EngineEvent]:
        if not self._primary_is_blocked():
            delivered = False
            self.last_engine = self.primary.name
            try:
                async for event in self.primary.reply(messages, tools):
                    delivered = True
                    yield event
                return
            except EngineQuotaExceeded as exc:
                if delivered:
                    raise EngineUnavailable(
                        f"{self.primary.name} esgotou a cota no meio da resposta"
                    ) from exc
                self._primary_blocked_until = self._clock() + self.retry_after

        if self.fallback is None:
            raise EngineUnavailable(
                f"{self.primary.name} sem cota e nenhum motor reserva configurado"
            )
        self.last_engine = self.fallback.name
        try:
            async for event in self.fallback.reply(messages, tools):
                yield event
        except EngineQuotaExceeded as exc:
            raise EngineUnavailable(
                f"{self.primary.name} e {self.fallback.name} estão sem cota neste momento"
            ) from exc
