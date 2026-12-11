"""F9-T03: comandos fixos também no texto digitado (spec offline-mode, AC002).

Motor, voz e banco são simulados; nada de API, microfone ou banco real.
"""

import asyncio
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
import qasync

from jarbas.engines.base import Done, TextDelta
from jarbas.engines.fake import FakeEngine
from jarbas.storage.chat_repository import ChatRepository
from jarbas.storage.db import Database
from jarbas.tools.basic import build_basic_tools
from jarbas.tools.files import build_file_tools
from jarbas.tools.registry import ToolRegistry
from jarbas.ui.chat import ChatController, VoiceServices
from jarbas.voice.commands import VoiceRouter
from jarbas.voice.tts import Speaker


class FakeTranscriber:
    def __init__(self, text: str) -> None:
        self.text = text

    async def transcribe(self, audio: bytes) -> str:
        return self.text


class FakeSpeechBackend:
    def __init__(self) -> None:
        self.spoken: list[str] = []

    def speak(self, text: str, on_word: Any, on_viseme: Any = None) -> None:
        self.spoken.append(text)
        on_word()


@pytest.fixture
def loop(qapp: Any) -> Iterator[qasync.QEventLoop]:
    loop = qasync.QEventLoop(qapp)
    asyncio.set_event_loop(loop)
    yield loop
    asyncio.set_event_loop(None)
    loop.close()


def _registry(folder: Path) -> ToolRegistry:
    registry = build_basic_tools(ToolRegistry(), now=lambda: datetime(2026, 12, 10, 14, 5))
    build_file_tools(registry, [folder])
    return registry


def _controller(
    tmp_path: Path,
    engine: FakeEngine,
    transcript: str = "",
    speech: FakeSpeechBackend | None = None,
) -> ChatController:
    database = Database(tmp_path / "jarbas.sqlite3")
    conn = database.connect()
    database.upgrade(conn)
    services = VoiceServices(
        transcriber=FakeTranscriber(transcript),  # type: ignore[arg-type]  # mesma interface
        router=VoiceRouter(_registry(tmp_path)),
        speaker=Speaker(backend=speech or FakeSpeechBackend()),
    )
    return ChatController(engine, ChatRepository(conn), voice=services)


def test_que_horas_digitado_responde_sem_motor_e_sem_falar(
    tmp_path: Path, loop: qasync.QEventLoop, qapp: Any
) -> None:
    speech = FakeSpeechBackend()
    engine = FakeEngine(script=[])
    controller = _controller(tmp_path, engine, speech=speech)

    loop.run_until_complete(controller.submit("que horas são?"))

    assert engine.calls == []  # script antes de LLM
    assert controller.messages == [
        {"role": "user", "content": "que horas são?"},
        {"role": "assistant", "content": "São 14h05."},
    ]
    assert speech.spoken == []  # digitado: não fala


def test_pedido_sem_comando_fixo_vai_ao_motor(
    tmp_path: Path, loop: qasync.QEventLoop, qapp: Any
) -> None:
    engine = FakeEngine(script=[[TextDelta("Uma piada."), Done()]])
    controller = _controller(tmp_path, engine)

    loop.run_until_complete(controller.submit("me conte uma piada"))

    assert len(engine.calls) == 1
    assert controller.messages[-1] == {"role": "assistant", "content": "Uma piada."}


def test_comando_com_confirmacao_pede_sim_na_tela_e_so_grava_depois(
    tmp_path: Path, loop: qasync.QEventLoop, qapp: Any
) -> None:
    target = tmp_path / "notas.md"
    controller = _controller(tmp_path, FakeEngine(script=[]))

    loop.run_until_complete(controller.submit(f"grava oi no arquivo {target}"))

    assert controller.voicePrompt == f"Confirma gravar em {target}? Diga sim ou não."
    assert not target.exists()
    controller.confirmVoice()
    assert controller.last_voice_task is not None
    loop.run_until_complete(controller.last_voice_task)
    assert target.read_text(encoding="utf-8") == "oi"
    assert controller.voicePrompt == ""


def test_fluxo_de_voz_passa_pela_tabela_uma_vez_so(
    tmp_path: Path, loop: qasync.QEventLoop, qapp: Any
) -> None:
    engine = FakeEngine(script=[])
    controller = _controller(tmp_path, engine, transcript="que horas são")
    router = controller._voice.router  # type: ignore[union-attr]  # VoiceServices montado acima
    seen: list[str] = []
    original = router.route

    async def spy(text: str) -> Any:
        seen.append(text)
        return await original(text)

    router.route = spy  # type: ignore[method-assign]

    controller.handleVoiceAudio(b"\x01\x00" * 1600)
    assert controller.last_voice_task is not None
    loop.run_until_complete(controller.last_voice_task)

    assert seen == ["que horas são"]
    assert controller.messages[-1] == {"role": "assistant", "content": "São 14h05."}
    assert engine.calls == []
