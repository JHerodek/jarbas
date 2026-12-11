"""Último recurso offline: Gemma 4 local pelo Ollama, com o pacote `ollama`.

O Jarbas só fala com o Ollama em `localhost` (a configuração rejeita outro endereço).
O Gemma recebe exatamente as ferramentas do registro do Jarbas, como o Gemini, e o laço
de chamadas de ferramenta é feito aqui. Nenhum dado sai do PC por este motor.
"""

from collections.abc import AsyncIterator, Sequence
from typing import Any

import httpx
import ollama

from jarbas.config import DEFAULT_GEMMA_MODEL, DEFAULT_OLLAMA_URL, validate_ollama_url
from jarbas.engines.base import (
    Done,
    EngineEvent,
    EngineUnavailable,
    Message,
    TextDelta,
    ToolSpec,
)
from jarbas.tools.registry import ToolError, ToolRegistry

# Limite de rodadas de ferramenta numa única resposta, para não entrar em laço.
MAX_TOOL_ROUNDS = 10
_NOT_FOUND = 404
_NO_TOOLS_HINT = "does not support tools"


class GemmaEngine:
    """Implementa `Engine` com o Gemma local e chamadas de ferramenta do Ollama."""

    name = "gemma"

    def __init__(
        self,
        system_prompt: str,
        registry: ToolRegistry,
        model: str = DEFAULT_GEMMA_MODEL,
        url: str = DEFAULT_OLLAMA_URL,
        client: ollama.AsyncClient | None = None,
    ) -> None:
        self.system_prompt = system_prompt
        self.registry = registry
        self.model = model
        self.url = validate_ollama_url(url)
        self._client = client

    def configure(self, model: str, url: str) -> None:
        """Atualiza modelo e endereço (vindos das configurações)."""
        self.url = validate_ollama_url(url)
        self.model = model
        self._client = None

    def _get_client(self) -> ollama.AsyncClient:
        if self._client is None:
            self._client = ollama.AsyncClient(host=self.url)
        return self._client

    async def reply(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
    ) -> AsyncIterator[EngineEvent]:
        # `tools` não é usado: o motor recebe o registro do Jarbas na construção.
        if not messages:
            raise ValueError("a conversa precisa de ao menos uma mensagem")
        history: list[ollama.Message] = [
            ollama.Message(role="system", content=self.system_prompt),
            *(ollama.Message(role=m.role, content=m.content) for m in messages),
        ]
        tool_defs = self._tool_defs()

        for _ in range(MAX_TOOL_ROUNDS):
            text, calls = await self._round(history, tool_defs)
            if text:
                yield TextDelta(text)
            if not calls:
                yield Done()
                return

            history.append(ollama.Message(role="assistant", content=text, tool_calls=calls))
            for call in calls:
                history.append(
                    ollama.Message(
                        role="tool",
                        content=await self._run_call(
                            call.function.name or "", dict(call.function.arguments or {})
                        ),
                        tool_name=call.function.name,
                    )
                )

        raise EngineUnavailable("o Gemma passou do limite de chamadas de ferramenta")

    async def _round(
        self, history: list[ollama.Message], tool_defs: list[dict[str, Any]]
    ) -> tuple[str, list[ollama.Message.ToolCall]]:
        """Uma chamada ao modelo em streaming: devolve o texto e as chamadas de ferramenta."""
        client = self._get_client()
        parts: list[str] = []
        calls: list[ollama.Message.ToolCall] = []
        try:
            stream = await client.chat(
                model=self.model,
                messages=history,
                tools=tool_defs or None,
                stream=True,
            )
            async for chunk in stream:
                if chunk.message.content:
                    parts.append(chunk.message.content)
                if chunk.message.tool_calls:
                    calls.extend(chunk.message.tool_calls)
        except ollama.ResponseError as exc:
            raise EngineUnavailable(_response_message(self.model, exc)) from exc
        except httpx.TransportError as exc:
            raise EngineUnavailable(
                "Ollama fora do ar: abra o app do Ollama no PC e tente de novo"
            ) from exc
        return "".join(parts), calls

    def _tool_defs(self) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": spec.name,
                    "description": spec.description,
                    "parameters": spec.parameters,
                },
            }
            for spec in self.registry.specs()
        ]

    async def _run_call(self, name: str, args: dict[str, Any]) -> str:
        """Executa uma chamada pelo registro e devolve o texto do resultado ao modelo."""
        try:
            return str(await self.registry.acall(name, args))
        except ToolError as exc:
            return f"erro: {exc}"


def _response_message(model: str, exc: ollama.ResponseError) -> str:
    if exc.status_code == _NOT_FOUND:
        return f"modelo {model!r} não baixado no Ollama; rode `ollama pull {model}`"
    if _NO_TOOLS_HINT in str(exc.error):
        return f"o modelo {model!r} não suporta ferramentas; escolha outro modelo nas configurações"
    return f"Ollama recusou a resposta (código {exc.status_code}): {exc.error}"
