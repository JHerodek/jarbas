"""Motor principal: Claude pelo Claude Agent SDK.

A autenticação segue o SDK: se `ANTHROPIC_API_KEY` estiver no ambiente, ela é usada;
senão, vale o login do Claude Code do usuário. Este módulo nunca lê nem grava segredos.

As ferramentas do registro do Jarbas entram em F3-T04. Até lá o motor não recebe
ferramentas nem as nativas do Claude Code (`tools=[]`).
"""

from collections.abc import AsyncIterator, Sequence

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKError,
    ResultMessage,
    TextBlock,
    query,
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

# Erros de mensagem do SDK que significam falta de cota ou de saldo.
_QUOTA_ERRORS = frozenset({"rate_limit", "billing_error"})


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

    def __init__(self, system_prompt: str, model: str | None = None) -> None:
        self.system_prompt = system_prompt
        self.model = model

    def _options(self) -> ClaudeAgentOptions:
        return ClaudeAgentOptions(
            system_prompt=self.system_prompt,
            model=self.model,
            tools=[],  # nenhuma ferramenta nativa do Claude Code
            setting_sources=[],  # não carrega CLAUDE.md nem configurações do projeto
            max_turns=1,
        )

    async def reply(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
    ) -> AsyncIterator[EngineEvent]:
        # `tools` fica de fora até F3-T04 (registro do Jarbas como MCP em processo).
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
