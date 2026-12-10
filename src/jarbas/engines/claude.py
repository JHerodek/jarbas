"""Motor principal: Claude pelo Claude Agent SDK.

A autenticação segue o SDK: se `ANTHROPIC_API_KEY` estiver no ambiente, ela é usada;
senão, vale o login do Claude Code do usuário. Este módulo nunca lê nem grava segredos.

As ferramentas do registro do Jarbas entram como servidor MCP em processo (`mcp__jarbas__*`).
Além delas, o Claude recebe as ferramentas nativas listadas em `NATIVE_TOOLS`, por decisão do
usuário em F3-T04 (registrada no plano); elas são pré-aprovadas, sem pergunta de permissão.
"""

from collections.abc import AsyncIterator, Sequence
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKError,
    McpSdkServerConfig,
    McpServerConfig,
    ResultMessage,
    SdkMcpTool,
    TextBlock,
    create_sdk_mcp_server,
    query,
    tool,
)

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

# Erros de mensagem do SDK que significam falta de cota ou de saldo.
_QUOTA_ERRORS = frozenset({"rate_limit", "billing_error"})

# Ferramentas nativas do Claude Code liberadas ao motor (decisão do usuário, F3-T04).
NATIVE_TOOLS: tuple[str, ...] = ("Read", "Glob", "Grep", "Edit", "Write", "Bash")
MCP_SERVER_NAME = "jarbas"
# Uma resposta com ferramentas precisa de mais de um turno do modelo.
MAX_TURNS = 20


def _sdk_tool(registry: ToolRegistry, spec: ToolSpec) -> SdkMcpTool[Any]:
    """Empacota uma ferramenta do registro para o servidor MCP em processo do SDK."""

    @tool(spec.name, spec.description, spec.parameters)
    async def handler(args: dict[str, Any]) -> dict[str, Any]:
        try:
            result = registry.call(spec.name, args)
        except ToolError as exc:
            return {"content": [{"type": "text", "text": str(exc)}], "is_error": True}
        return {"content": [{"type": "text", "text": str(result)}]}

    return handler


def build_mcp_server(registry: ToolRegistry) -> McpSdkServerConfig:
    """Servidor MCP em processo com exatamente as ferramentas do registro."""
    return create_sdk_mcp_server(
        name=MCP_SERVER_NAME,
        tools=[_sdk_tool(registry, spec) for spec in registry.specs()],
    )


def _render_prompt(messages: Sequence[Message]) -> str:
    """Junta o histórico num único prompt: o SDK recebe texto único por consulta."""
    if not messages:
        raise ValueError("a conversa precisa de ao menos uma mensagem")
    last = messages[-1]
    if len(messages) == 1:
        return last.content
    history = "\n".join(
        f"{'Usuário' if m.role == 'user' else 'Jarbas'}: {m.content}" for m in messages[:-1]
    )
    return f"Histórico da conversa:\n{history}\n\nNova mensagem do usuário:\n{last.content}"


class ClaudeEngine:
    """Implementa `Engine` com o Claude Agent SDK."""

    name = "claude"

    def __init__(
        self,
        system_prompt: str,
        model: str | None = None,
        registry: ToolRegistry | None = None,
    ) -> None:
        self.system_prompt = system_prompt
        self.model = model
        self.registry = registry

    def _options(self) -> ClaudeAgentOptions:
        mcp_servers: dict[str, McpServerConfig] = {}
        allowed = list(NATIVE_TOOLS)
        if self.registry is not None:
            mcp_servers[MCP_SERVER_NAME] = build_mcp_server(self.registry)
            allowed += [f"mcp__{MCP_SERVER_NAME}__{spec.name}" for spec in self.registry.specs()]
        return ClaudeAgentOptions(
            system_prompt=self.system_prompt,
            model=self.model,
            tools=list(NATIVE_TOOLS),
            allowed_tools=allowed,
            mcp_servers=mcp_servers,
            setting_sources=[],  # não carrega CLAUDE.md nem configurações do projeto
            max_turns=MAX_TURNS,
        )

    async def reply(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
    ) -> AsyncIterator[EngineEvent]:
        # `tools` não é usado: o motor recebe o registro do Jarbas na construção.
        prompt = _render_prompt(messages)
        try:
            async for message in query(prompt=prompt, options=self._options()):
                if isinstance(message, AssistantMessage):
                    if message.error in _QUOTA_ERRORS:
                        raise EngineQuotaExceeded(f"Claude sem cota: {message.error}")
                    if message.error:
                        raise EngineUnavailable(f"Claude indisponível: {message.error}")
                    for block in message.content:
                        if isinstance(block, TextBlock) and block.text:
                            yield TextDelta(block.text)
                elif isinstance(message, ResultMessage) and message.is_error:
                    raise EngineUnavailable(message.result or "Claude retornou erro")
        except ClaudeSDKError as exc:
            raise EngineUnavailable(str(exc)) from exc
        yield Done()
