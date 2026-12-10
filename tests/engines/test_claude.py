import asyncio
from collections.abc import AsyncIterator, Callable
from typing import Any

import pytest
from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKError,
    ResultMessage,
    TextBlock,
)

import jarbas.engines.claude as claude_module
from jarbas.engines.base import (
    Done,
    EngineQuotaExceeded,
    EngineUnavailable,
    Message,
    TextDelta,
)
from jarbas.engines.claude import ClaudeEngine

PERSONA = "Você é um mordomo formal."


def _result(is_error: bool = False, result: str | None = None) -> ResultMessage:
    return ResultMessage(
        subtype="error" if is_error else "success",
        duration_ms=1,
        duration_api_ms=1,
        is_error=is_error,
        num_turns=1,
        session_id="sessao-teste",
        result=result,
    )


def _assistant(*texts: str, error: str | None = None) -> AssistantMessage:
    return AssistantMessage(
        content=[TextBlock(text=t) for t in texts],
        model="modelo-teste",
        error=error,  # type: ignore[arg-type]
    )


def _fake_query(
    *messages: Any,
    raise_error: Exception | None = None,
) -> tuple[Callable[..., AsyncIterator[Any]], list[dict[str, Any]]]:
    """Substitui `query` do SDK: registra as chamadas e emite as mensagens dadas."""
    calls: list[dict[str, Any]] = []

    async def fake(*, prompt: str, options: ClaudeAgentOptions | None = None) -> AsyncIterator[Any]:
        calls.append({"prompt": prompt, "options": options})
        for message in messages:
            yield message
        if raise_error is not None:
            raise raise_error

    return fake, calls


async def _collect(engine: ClaudeEngine, messages: list[Message]) -> list[Any]:
    return [event async for event in engine.reply(messages, [])]


def test_streams_text_and_ends_with_done(monkeypatch: pytest.MonkeyPatch) -> None:
    fake, calls = _fake_query(_assistant("Boa noite, "), _assistant("senhor."), _result())
    monkeypatch.setattr(claude_module, "query", fake)
    engine = ClaudeEngine(system_prompt=PERSONA)

    events = asyncio.run(_collect(engine, [Message(role="user", content="oi")]))

    assert events == [TextDelta("Boa noite, "), TextDelta("senhor."), Done()]
    assert calls[0]["prompt"] == "oi"


def test_options_keep_project_settings_out(monkeypatch: pytest.MonkeyPatch) -> None:
    fake, calls = _fake_query(_result())
    monkeypatch.setattr(claude_module, "query", fake)

    asyncio.run(_collect(ClaudeEngine(system_prompt=PERSONA), [Message("user", "oi")]))

    options = calls[0]["options"]
    assert options.system_prompt == PERSONA
    assert options.setting_sources == []
    assert options.tools == list(claude_module.NATIVE_TOOLS)
    assert options.mcp_servers == {}
    assert options.allowed_tools == []


def test_history_is_rendered_into_prompt(monkeypatch: pytest.MonkeyPatch) -> None:
    fake, calls = _fake_query(_result())
    monkeypatch.setattr(claude_module, "query", fake)
    history = [
        Message(role="user", content="qual o seu nome?"),
        Message(role="assistant", content="Jarbas, às suas ordens."),
        Message(role="user", content="e a hora?"),
    ]

    asyncio.run(_collect(ClaudeEngine(system_prompt=PERSONA), history))

    prompt = calls[0]["prompt"]
    assert "Usuário: qual o seu nome?" in prompt
    assert "Jarbas: Jarbas, às suas ordens." in prompt
    assert prompt.endswith("e a hora?")


@pytest.mark.parametrize("error", ["rate_limit", "billing_error"])
def test_quota_error_becomes_engine_quota_exceeded(
    monkeypatch: pytest.MonkeyPatch, error: str
) -> None:
    fake, _ = _fake_query(_assistant(error=error))
    monkeypatch.setattr(claude_module, "query", fake)

    with pytest.raises(EngineQuotaExceeded):
        asyncio.run(_collect(ClaudeEngine(system_prompt=PERSONA), [Message("user", "oi")]))


def test_other_assistant_error_becomes_engine_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    fake, _ = _fake_query(_assistant(error="authentication_failed"))
    monkeypatch.setattr(claude_module, "query", fake)

    with pytest.raises(EngineUnavailable):
        asyncio.run(_collect(ClaudeEngine(system_prompt=PERSONA), [Message("user", "oi")]))


def test_result_error_becomes_engine_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    fake, _ = _fake_query(_result(is_error=True, result="falha de rede"))
    monkeypatch.setattr(claude_module, "query", fake)

    with pytest.raises(EngineUnavailable, match="falha de rede"):
        asyncio.run(_collect(ClaudeEngine(system_prompt=PERSONA), [Message("user", "oi")]))


def test_sdk_exception_becomes_engine_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    fake, _ = _fake_query(raise_error=ClaudeSDKError("CLI não encontrada"))
    monkeypatch.setattr(claude_module, "query", fake)

    with pytest.raises(EngineUnavailable, match="CLI não encontrada"):
        asyncio.run(_collect(ClaudeEngine(system_prompt=PERSONA), [Message("user", "oi")]))
