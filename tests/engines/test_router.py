import asyncio
from collections.abc import AsyncIterator
from typing import Any

import pytest

from jarbas.engines.base import (
    Done,
    EngineEvent,
    EngineQuotaExceeded,
    EngineUnavailable,
    Message,
    TextDelta,
)
from jarbas.engines.fake import FakeEngine
from jarbas.engines.router import EngineRouter

MESSAGES = [Message("user", "oi"), Message("assistant", "Às suas ordens."), Message("user", "e?")]
OK = [TextDelta("resposta"), Done()]


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def _claude(*script: Any) -> FakeEngine:
    return FakeEngine(name="claude", script=list(script))


def _gemini(*script: Any) -> FakeEngine:
    return FakeEngine(name="gemini", script=list(script))


async def _collect(router: EngineRouter, messages: list[Message] = MESSAGES) -> list[EngineEvent]:
    return [event async for event in router.reply(messages, [])]


def _run(router: EngineRouter, messages: list[Message] = MESSAGES) -> list[EngineEvent]:
    return asyncio.run(_collect(router, messages))


def test_modo_claude_usa_so_o_claude() -> None:
    claude, gemini = _claude(OK), _gemini()
    router = EngineRouter(claude, gemini, mode="claude")

    assert _run(router) == OK
    assert gemini.calls == []
    assert router.last_engine == "claude"


def test_modo_claude_sem_cota_explica_sem_trocar() -> None:
    claude, gemini = _claude(EngineQuotaExceeded("cota")), _gemini(OK)
    router = EngineRouter(claude, gemini, mode="claude")

    with pytest.raises(EngineUnavailable, match="não troca de motor"):
        _run(router)
    assert gemini.calls == []


def test_modo_gemini_usa_so_o_gemini() -> None:
    claude, gemini = _claude(), _gemini(OK)
    router = EngineRouter(claude, gemini, mode="gemini")

    assert _run(router) == OK
    assert claude.calls == []
    assert router.last_engine == "gemini"


def test_modo_gemini_sem_motor_configurado_falha_com_mensagem() -> None:
    router = EngineRouter(_claude(), None, mode="gemini")

    with pytest.raises(EngineUnavailable, match="Gemini não configurado"):
        _run(router)


def test_auto_responde_pelo_claude_quando_ha_cota() -> None:
    claude, gemini = _claude(OK), _gemini()
    router = EngineRouter(claude, gemini, mode="auto")

    assert _run(router) == OK
    assert gemini.calls == []


def test_auto_troca_para_o_gemini_com_o_historico_completo() -> None:
    claude, gemini = _claude(EngineQuotaExceeded("cota")), _gemini(OK)
    router = EngineRouter(claude, gemini, mode="auto", clock=Clock())

    assert _run(router) == OK
    assert gemini.calls == [MESSAGES]
    assert router.last_engine == "gemini"


def test_auto_nao_repete_claude_durante_o_intervalo_e_volta_depois() -> None:
    clock = Clock()
    claude = _claude(EngineQuotaExceeded("cota"), OK)
    gemini = _gemini(OK, OK)
    router = EngineRouter(claude, gemini, mode="auto", retry_after=60, clock=clock)

    _run(router)  # Claude esgota, Gemini responde
    clock.now = 30
    _run(router)  # ainda no intervalo: Claude nem é chamado
    assert len(claude.calls) == 1
    assert len(gemini.calls) == 2

    clock.now = 61
    assert _run(router) == OK  # passou o intervalo: volta ao Claude
    assert len(claude.calls) == 2
    assert router.last_engine == "claude"


def test_auto_com_os_dois_esgotados_avisa_com_clareza() -> None:
    claude = _claude(EngineQuotaExceeded("cota"))
    gemini = _gemini(EngineQuotaExceeded("cota"))
    router = EngineRouter(claude, gemini, mode="auto", clock=Clock())

    with pytest.raises(EngineUnavailable, match="sem cota neste momento"):
        _run(router)


def test_auto_sem_motor_reserva_avisa_com_clareza() -> None:
    router = EngineRouter(_claude(EngineQuotaExceeded("cota")), None, mode="auto")

    with pytest.raises(EngineUnavailable, match="nenhum motor reserva"):
        _run(router)


class _FailsMidStream:
    """Motor que entrega um pedaço de texto e só depois esgota a cota."""

    name = "claude"

    async def reply(self, messages: Any, tools: Any) -> AsyncIterator[EngineEvent]:
        yield TextDelta("começo")
        raise EngineQuotaExceeded("cota")


def test_quota_no_meio_da_resposta_nao_repete_texto_no_gemini() -> None:
    claude = _FailsMidStream()
    gemini = _gemini(OK)
    router = EngineRouter(claude, gemini, mode="auto", clock=Clock())  # type: ignore[arg-type]

    events: list[EngineEvent] = []

    async def consume() -> None:
        async for event in router.reply(MESSAGES, []):
            events.append(event)

    with pytest.raises(EngineUnavailable, match="no meio da resposta"):
        asyncio.run(consume())

    assert events == [TextDelta("começo")]
    assert gemini.calls == []


def test_erro_que_nao_e_cota_nao_troca_de_motor() -> None:
    claude = _claude(EngineUnavailable("sem login"))
    gemini = _gemini(OK)
    router = EngineRouter(claude, gemini, mode="auto", clock=Clock())

    with pytest.raises(EngineUnavailable, match="sem login"):
        _run(router)
    assert gemini.calls == []
