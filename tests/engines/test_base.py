import asyncio

import pytest

from jarbas.engines.base import (
    Done,
    Engine,
    EngineEvent,
    EngineQuotaExceeded,
    EngineUnavailable,
    Message,
    TextDelta,
    ToolCall,
)
from jarbas.engines.fake import FakeEngine


async def _collect(engine: Engine, text: str) -> list[EngineEvent]:
    events: list[EngineEvent] = []
    async for event in engine.reply([Message(role="user", content=text)], []):
        events.append(event)
    return events


def test_fake_engine_streams_scripted_reply() -> None:
    engine = FakeEngine(script=[[TextDelta("Boa noite. "), TextDelta("Pois não."), Done()]])

    events = asyncio.run(_collect(engine, "oi"))

    assert events == [TextDelta("Boa noite. "), TextDelta("Pois não."), Done()]
    assert engine.calls == [[Message(role="user", content="oi")]]


def test_fake_engine_emits_tool_call() -> None:
    engine = FakeEngine(script=[[ToolCall(name="get_time", arguments={}), Done()]])

    events = asyncio.run(_collect(engine, "que horas são?"))

    assert events[0] == ToolCall(name="get_time", arguments={})


def test_fake_engine_raises_configured_quota_error() -> None:
    engine = FakeEngine(script=[EngineQuotaExceeded("limite do dia")])

    with pytest.raises(EngineQuotaExceeded, match="limite do dia"):
        asyncio.run(_collect(engine, "oi"))


def test_fake_engine_uses_script_in_order() -> None:
    engine = FakeEngine(script=[[TextDelta("primeira"), Done()], [TextDelta("segunda"), Done()]])

    assert asyncio.run(_collect(engine, "a")) == [TextDelta("primeira"), Done()]
    assert asyncio.run(_collect(engine, "b")) == [TextDelta("segunda"), Done()]
    assert len(engine.calls) == 2


def test_fake_engine_without_script_is_unavailable() -> None:
    engine = FakeEngine()

    with pytest.raises(EngineUnavailable):
        asyncio.run(_collect(engine, "oi"))
