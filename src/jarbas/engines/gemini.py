"""Motor reserva: Gemini pela API do Google AI Studio, com `google-genai`.

A chave vem só da variável de ambiente `GEMINI_API_KEY`; nunca é gravada, logada
nem enviada ao modelo. O Gemini recebe exatamente as ferramentas do registro do Jarbas,
sem as nativas do Claude Code, e o laço de chamadas de ferramenta é feito aqui.
"""

import asyncio
import os
from collections.abc import AsyncIterator, Sequence
from typing import Any

from google import genai
from google.genai import errors, types

from jarbas.engines.base import (
    Done,
    EngineEvent,
    EngineQuotaExceeded,
    EngineUnavailable,
    Message,
    TextDelta,
    ToolSpec,
)
from jarbas.tools.registry import ToolError, ToolRegistry

GEMINI_API_KEY_ENV = "GEMINI_API_KEY"
# Limite de rodadas de ferramenta numa única resposta, para não entrar em laço.
MAX_TOOL_ROUNDS = 10
_QUOTA_CODE = 429


class GeminiEngine:
    """Implementa `Engine` com o Gemini e function calling sobre o registro do Jarbas."""

    name = "gemini"

    def __init__(
        self,
        system_prompt: str,
        registry: ToolRegistry,
        model: str = "",
        client: genai.Client | None = None,
        api_key: str | None = None,
    ) -> None:
        self.system_prompt = system_prompt
        self.registry = registry
        self.model = model
        self._client = client
        self._api_key = api_key

    def configure(self, model: str, api_key: str | None) -> None:
        """Atualiza modelo e chave (vindos da tela de configurações)."""
        self.model = model
        self._api_key = api_key
        self._client = None

    def _get_client(self) -> genai.Client:
        if self._client is None:
            api_key = self._api_key or os.environ.get(GEMINI_API_KEY_ENV)
            if not api_key:
                raise EngineUnavailable(f"{GEMINI_API_KEY_ENV} não definida no ambiente")
            self._client = genai.Client(api_key=api_key)
        return self._client

    def _config(self) -> types.GenerateContentConfig:
        declarations = [_declaration(spec) for spec in self.registry.specs()]
        return types.GenerateContentConfig(
            system_instruction=self.system_prompt,
            tools=[types.Tool(function_declarations=declarations)] if declarations else None,
            # O laço de ferramentas é feito aqui, passando pelo registro; o SDK não executa sozinho.
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )

    async def reply(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
    ) -> AsyncIterator[EngineEvent]:
        # `tools` não é usado: o motor recebe o registro do Jarbas na construção.
        if not self.model:
            raise EngineUnavailable("defina o modelo do Gemini nas configurações")
        if not messages:
            raise ValueError("a conversa precisa de ao menos uma mensagem")
        contents: list[types.Content] = [
            types.Content(
                role="user" if m.role == "user" else "model",
                parts=[types.Part(text=m.content)],
            )
            for m in messages
        ]
        config = self._config()

        for _ in range(MAX_TOOL_ROUNDS):
            response = await self._generate(contents, config)
            calls = response.function_calls or []
            if not calls:
                text = response.text or ""
                if text:
                    yield TextDelta(text)
                yield Done()
                return

            if response.candidates and response.candidates[0].content is not None:
                contents.append(response.candidates[0].content)
            contents.append(
                types.Content(
                    role="user",
                    parts=[
                        self._run_call(call.name or "", dict(call.args or {})) for call in calls
                    ],
                )
            )

        raise EngineUnavailable("o Gemini passou do limite de chamadas de ferramenta")

    async def _generate(
        self, contents: list[types.Content], config: types.GenerateContentConfig
    ) -> types.GenerateContentResponse:
        client = self._get_client()
        try:
            return await asyncio.to_thread(
                client.models.generate_content,
                model=self.model,
                contents=contents,
                config=config,
            )
        except errors.APIError as exc:
            if exc.code == _QUOTA_CODE:
                raise EngineQuotaExceeded("Gemini sem cota no plano gratuito") from exc
            raise EngineUnavailable(f"Gemini indisponível (código {exc.code})") from exc
        except Exception as exc:
            # Sem rede o SDK lança erro de transporte (httpx), que não é `APIError`: sem isto o
            # roteador não tentaria o Gemma.
            raise EngineUnavailable("Gemini fora do alcance: confira a conexão") from exc

    def _run_call(self, name: str, args: dict[str, Any]) -> types.Part:
        """Executa uma chamada de ferramenta pelo registro e devolve o resultado ao modelo."""
        try:
            payload: dict[str, Any] = {"result": str(self.registry.call(name, args))}
        except ToolError as exc:
            payload = {"error": str(exc)}
        return types.Part.from_function_response(name=name, response=payload)


def _declaration(spec: ToolSpec) -> types.FunctionDeclaration:
    return types.FunctionDeclaration(
        name=spec.name,
        description=spec.description,
        parameters_json_schema=spec.parameters,
    )
