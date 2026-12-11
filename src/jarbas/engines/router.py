"""Roteador de motores: escolhe o Claude, o Gemini ou a IA local conforme o modo da configuração.

- `claude`, `gemini`, `gemma`: só o motor escolhido; se ele falhar, a resposta
  falha com mensagem clara.
- `auto`: a ordem é Claude → Gemini → IA local. `EngineQuotaExceeded` ou `EngineUnavailable`
  de um motor passa para o próximo. Quem esgotou a cota fica de fora por `retry_after`
  segundos; depois o roteador tenta o Claude de novo.

Com `claude_enabled = False` o Claude fica configurado, mas nunca é chamado: o modo `auto`
segue Gemini → IA local e o modo `claude` responde que ele está desligado.

A troca só acontece antes de qualquer texto ter sido entregue, para não repetir pedaços
da resposta. O histórico inteiro vai ao motor ativo a cada chamada.
"""

import time
from collections.abc import AsyncIterator, Callable, Sequence

from jarbas.config import Engine as EngineMode
from jarbas.engines.base import (
    Engine,
    EngineError,
    EngineEvent,
    EngineQuotaExceeded,
    EngineUnavailable,
    Message,
    ToolSpec,
)

DEFAULT_RETRY_AFTER_SECONDS = 300.0
CLAUDE_DISABLED_MESSAGE = "O Claude está desligado nas Configurações."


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
        local: Engine | None = None,
        claude_enabled: bool = True,
    ) -> None:
        self.primary = primary
        # Motor reserva na nuvem (Gemini) e último recurso local (IA local pelo Foundry Local).
        self.fallback = fallback
        self.local = local
        self.mode = mode
        self.claude_enabled = claude_enabled
        self.retry_after = retry_after
        self._clock = clock
        # Motor → instante até o qual ele fica fora da ordem automática (após cota esgotada).
        self._blocked_until: dict[str, float] = {}
        # Nome do motor que respondeu por último; a interface usa para o indicador.
        self.last_engine: str | None = None

    def _auto_order(self) -> list[Engine]:
        primary = self.primary if self.claude_enabled else None
        return [engine for engine in (primary, self.fallback, self.local) if engine is not None]

    def first_choice(self) -> Engine | None:
        """Motor que o modo atual tenta primeiro (o indicador o mostra antes da resposta)."""
        if self.mode == "claude":
            return self.primary if self.claude_enabled else None
        if self.mode == "gemini":
            return self.fallback
        if self.mode == "gemma":
            return self.local
        order = self._auto_order()
        return order[0] if order else None

    def _is_blocked(self, engine: Engine) -> bool:
        until = self._blocked_until.get(engine.name)
        if until is None:
            return False
        if self._clock() >= until:
            del self._blocked_until[engine.name]
            return False
        return True

    async def reply(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
    ) -> AsyncIterator[EngineEvent]:
        if self.mode == "claude":
            async for event in self._only_primary(messages, tools):
                yield event
        elif self.mode == "gemini":
            async for event in self._only(self.fallback, "Gemini não configurado", messages, tools):
                yield event
        elif self.mode == "gemma":
            async for event in self._only(self.local, "IA local não configurada", messages, tools):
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
        if not self.claude_enabled:
            raise EngineUnavailable(CLAUDE_DISABLED_MESSAGE)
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
        problems: list[str] = []
        all_quota = True
        for engine in self._auto_order():
            if self._is_blocked(engine):
                problems.append(f"{engine.name} sem cota no momento")
                continue
            self.last_engine = engine.name
            delivered = False
            try:
                async for event in engine.reply(messages, tools):
                    delivered = True
                    yield event
                return
            except EngineError as exc:
                if delivered:
                    raise EngineUnavailable(
                        f"{engine.name} falhou no meio da resposta: {exc}"
                    ) from exc
                if isinstance(exc, EngineQuotaExceeded):
                    self._blocked_until[engine.name] = self._clock() + self.retry_after
                else:
                    all_quota = False
                problems.append(f"{engine.name}: {exc}")

        raise EngineUnavailable(self._exhausted_message(problems, all_quota))

    def _exhausted_message(self, problems: list[str], all_quota: bool) -> str:
        if not self._auto_order():
            return "nenhum motor ligado: " + CLAUDE_DISABLED_MESSAGE
        if len(self._auto_order()) == 1:
            if all_quota:
                return f"{self._auto_order()[0].name} sem cota e nenhum motor reserva configurado"
            return problems[0]
        if all_quota:
            names = " e ".join(engine.name for engine in self._auto_order())
            return f"{names} estão sem cota neste momento"
        return "nenhum motor disponível agora: " + "; ".join(problems)
