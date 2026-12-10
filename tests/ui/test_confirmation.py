import asyncio
from collections.abc import Iterator
from typing import Any

import pytest
import qasync

from jarbas.engines.fake import FakeEngine
from jarbas.ui.chat import ChatController


@pytest.fixture
def loop(qapp: Any) -> Iterator[qasync.QEventLoop]:
    loop = qasync.QEventLoop(qapp)
    asyncio.set_event_loop(loop)
    yield loop
    asyncio.set_event_loop(None)
    loop.close()


def _ask_and_answer(
    loop: qasync.QEventLoop, controller: ChatController, answer: bool
) -> tuple[bool, str]:
    """Pede confirmação de um Bash, responde na tela e devolve (decisão, texto mostrado)."""
    shown: list[str] = []

    async def scenario() -> bool:
        task = asyncio.ensure_future(
            controller.request_confirmation("Bash", {"command": "dir C:\\temp"})
        )
        await asyncio.sleep(0)
        shown.append(controller.pendingConfirm)
        controller.answerConfirmation(answer)
        return await task

    decision = loop.run_until_complete(scenario())
    return decision, shown[0]


def test_resposta_permitir_libera_a_acao(loop: qasync.QEventLoop, qapp: Any) -> None:
    controller = ChatController(FakeEngine(name="claude"))

    decision, shown = _ask_and_answer(loop, controller, True)

    assert decision is True
    assert "Bash" in shown and "dir C:" in shown


def test_resposta_recusar_bloqueia_a_acao(loop: qasync.QEventLoop, qapp: Any) -> None:
    controller = ChatController(FakeEngine(name="claude"))

    decision, _ = _ask_and_answer(loop, controller, False)

    assert decision is False


def test_pedido_some_depois_da_resposta(loop: qasync.QEventLoop, qapp: Any) -> None:
    controller = ChatController(FakeEngine(name="claude"))

    _ask_and_answer(loop, controller, True)

    assert controller.pendingConfirm == ""


def test_segundo_pedido_enquanto_um_esta_aberto_e_recusado(
    loop: qasync.QEventLoop, qapp: Any
) -> None:
    controller = ChatController(FakeEngine(name="claude"))

    async def scenario() -> tuple[bool, bool]:
        first = asyncio.ensure_future(controller.request_confirmation("Write", {"file_path": "a"}))
        await asyncio.sleep(0)
        second = await controller.request_confirmation("Bash", {"command": "x"})
        controller.answerConfirmation(True)
        return await first, second

    first_decision, second_decision = loop.run_until_complete(scenario())

    assert first_decision is True
    assert second_decision is False


def test_resposta_sem_pedido_aberto_nao_faz_nada(loop: qasync.QEventLoop, qapp: Any) -> None:
    controller = ChatController(FakeEngine(name="claude"))

    controller.answerConfirmation(True)

    assert controller.pendingConfirm == ""
