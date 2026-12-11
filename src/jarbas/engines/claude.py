"""Motor principal: Claude pelo Claude Agent SDK.

A autenticação segue o SDK: se `ANTHROPIC_API_KEY` estiver no ambiente, ela é usada;
senão, vale o login do Claude Code do usuário. Este módulo nunca lê nem grava segredos.

As ferramentas do registro do Jarbas entram como servidor MCP em processo (`mcp__jarbas__*`),
pré-aprovadas porque já têm escopo próprio. As nativas do Claude Code (`NATIVE_TOOLS`), liberadas
por decisão do usuário em F3-T04, passam por `_can_use_tool`:
- Read, Glob e Grep só leem dentro das pastas permitidas;
- Edit, Write e Bash só rodam depois de confirmação do usuário na tela (`confirm`);
- sem nenhuma pasta permitida, nenhuma nativa roda; o diretório de trabalho é a primeira pasta.

Limite conhecido: o Bash herda o ambiente do processo, então qualquer credencial que o próprio
CLI use (por exemplo `ANTHROPIC_API_KEY`) fica visível a ele. A chave do Gemini é removida do
ambiente pelo app antes de o SDK iniciar.
"""

from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from pathlib import Path
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKError,
    McpSdkServerConfig,
    McpServerConfig,
    PermissionResultAllow,
    PermissionResultDeny,
    ResultMessage,
    SdkMcpTool,
    TextBlock,
    ToolPermissionContext,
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
# Nativas que só leem: checadas pelo escopo de pastas, sem pedir confirmação.
_READ_ONLY_TOOLS = frozenset({"Read", "Glob", "Grep"})
# Nativas que alteram o computador: exigem confirmação na tela.
_CONFIRMED_TOOLS = frozenset({"Edit", "Write", "Bash"})
MCP_SERVER_NAME = "jarbas"
MCP_PREFIX = f"mcp__{MCP_SERVER_NAME}__"
# Pergunta ao usuário; devolve True se ele autorizar.
Confirm = Callable[[str, dict[str, Any]], Awaitable[bool]]
# Uma resposta com ferramentas precisa de mais de um turno do modelo.
MAX_TURNS = 20


def _sdk_tool(registry: ToolRegistry, spec: ToolSpec) -> SdkMcpTool[Any]:
    """Empacota uma ferramenta do registro para o servidor MCP em processo do SDK."""

    @tool(spec.name, spec.description, spec.parameters)
    async def handler(args: dict[str, Any]) -> dict[str, Any]:
        try:
            result = await registry.acall(spec.name, args)
        except ToolError as exc:
            return {"content": [{"type": "text", "text": str(exc)}], "is_error": True}
        except Exception:
            # Mensagem fixa: a exceção original pode trazer caminhos fora das pastas permitidas.
            return {
                "content": [{"type": "text", "text": f"erro ao executar {spec.name}"}],
                "is_error": True,
            }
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
        folders: Sequence[Path] = (),
        confirm: Confirm | None = None,
    ) -> None:
        self.system_prompt = system_prompt
        self.model = model
        self.registry = registry
        self.folders = tuple(folder.resolve() for folder in folders)
        # Sem confirmação configurada, Edit, Write e Bash são recusados.
        self.confirm = confirm

    def _options(self) -> ClaudeAgentOptions:
        mcp_servers: dict[str, McpServerConfig] = {}
        allowed: list[str] = []
        if self.registry is not None:
            mcp_servers[MCP_SERVER_NAME] = build_mcp_server(self.registry)
            allowed = [f"{MCP_PREFIX}{spec.name}" for spec in self.registry.specs()]
        return ClaudeAgentOptions(
            system_prompt=self.system_prompt,
            model=self.model,
            tools=list(NATIVE_TOOLS),
            allowed_tools=allowed,  # nativas não entram aqui: passam por can_use_tool
            mcp_servers=mcp_servers,
            cwd=str(self.folders[0]) if self.folders else None,
            can_use_tool=self._can_use_tool,
            setting_sources=[],  # não carrega CLAUDE.md nem configurações do projeto
            max_turns=MAX_TURNS,
        )

    def _inside_folders(self, raw: str) -> bool:
        """Confere se o caminho, resolvido, fica dentro de uma pasta permitida."""
        if not self.folders:
            return False
        candidate = Path(raw)
        if not candidate.is_absolute():
            candidate = self.folders[0] / candidate
        resolved = candidate.resolve()
        return any(resolved.is_relative_to(root) for root in self.folders)

    async def _can_use_tool(
        self,
        tool_name: str,
        tool_input: dict[str, Any],
        context: ToolPermissionContext,
    ) -> PermissionResultAllow | PermissionResultDeny:
        """Decide cada nativa: escopo para leitura, confirmação para o que altera."""
        if tool_name.startswith(MCP_PREFIX):
            return PermissionResultAllow(updated_input=tool_input)
        if tool_name not in NATIVE_TOOLS:
            return PermissionResultDeny(message=f"ferramenta não permitida: {tool_name}")
        if not self.folders:
            return PermissionResultDeny(message="nenhuma pasta permitida na configuração")

        if tool_name in _READ_ONLY_TOOLS:
            raw = str(tool_input.get("file_path") or tool_input.get("path") or ".")
            if not self._inside_folders(raw):
                return PermissionResultDeny(message="caminho fora das pastas permitidas")
            return PermissionResultAllow(updated_input=tool_input)

        if tool_name in _CONFIRMED_TOOLS:
            if tool_name != "Bash":
                raw = str(tool_input.get("file_path") or "")
                if not self._inside_folders(raw):
                    return PermissionResultDeny(message="caminho fora das pastas permitidas")
            if self.confirm is None:
                return PermissionResultDeny(message="confirmação indisponível")
            if await self.confirm(tool_name, dict(tool_input)):
                return PermissionResultAllow(updated_input=tool_input)
            return PermissionResultDeny(message="recusado pelo usuário")

        return PermissionResultDeny(message=f"ferramenta não permitida: {tool_name}")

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
