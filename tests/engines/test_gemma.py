import asyncio
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any

import httpx
import ollama
import pytest

from jarbas.config import ConfigError
from jarbas.engines.base import Done, EngineQuotaExceeded, EngineUnavailable, Message, TextDelta
from jarbas.engines.gemma import GemmaEngine
from jarbas.tools.basic import build_basic_tools
from jarbas.tools.registry import ToolRegistry

PERSONA = "Você é um mordomo formal."
MODEL = "gemma4:e4b"


class FakeChat:
    """Substitui `AsyncClient.chat`: entrega chunks prontos ou levanta o erro indicado."""

    def __init__(self, *responses: list[ollama.ChatResponse] | Exception) -> None:
        self._responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    async def chat(self, **kwargs: Any) -> AsyncIterator[ollama.ChatResponse]:
        self.calls.append(kwargs)
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return _stream(item)


async def _stream(chunks: list[ollama.ChatResponse]) -> AsyncIterator[ollama.ChatResponse]:
    for chunk in chunks:
        yield chunk


class FakeClient:
    def __init__(self, chat: FakeChat) -> None:
        self.chat = chat.chat
        self.calls = chat.calls


def _text(*parts: str) -> list[ollama.ChatResponse]:
    return [
        ollama.ChatResponse(
            model=MODEL,
            message=ollama.Message(role="assistant", content=part),
            done=False,
        )
        for part in parts
    ]


def _call(name: str, args: dict[str, Any]) -> list[ollama.ChatResponse]:
    tool_call = ollama.Message.ToolCall(
        function=ollama.Message.ToolCall.Function(name=name, arguments=args)
    )
    return [
        ollama.ChatResponse(
            model=MODEL,
            message=ollama.Message(role="assistant", tool_calls=[tool_call]),
            done=True,
        )
    ]


def _registry() -> ToolRegistry:
    return build_basic_tools(
        ToolRegistry(),
        now=lambda: datetime(2026, 12, 10, 9, 30),
        apps={"notas": "C:/Apps/notas.exe"},
        launch=lambda argv: None,
    )


def _engine(chat: FakeChat, registry: ToolRegistry | None = None) -> GemmaEngine:
    return GemmaEngine(
        system_prompt=PERSONA,
        registry=registry or _registry(),
        model=MODEL,
        client=FakeClient(chat),  # type: ignore[arg-type]
    )


async def _collect(engine: GemmaEngine, messages: list[Message]) -> list[Any]:
    return [event async for event in engine.reply(messages, [])]


def _run(engine: GemmaEngine, messages: list[Message]) -> list[Any]:
    return asyncio.run(_collect(engine, messages))


def test_resposta_em_streaming_vira_texto_e_termina_com_done() -> None:
    chat = FakeChat(_text("Bom ", "dia."))
    engine = _engine(chat)

    events = _run(engine, [Message(role="user", content="oi")])

    assert events == [TextDelta("Bom dia."), Done()]
    sent = chat.calls[0]
    assert sent["model"] == MODEL
    assert sent["stream"] is True
    assert sent["messages"][0].role == "system"
    assert sent["messages"][0].content == PERSONA


def test_ferramentas_do_registro_viram_definicoes_do_ollama() -> None:
    chat = FakeChat(_text("ok"))
    engine = _engine(chat)

    _run(engine, [Message(role="user", content="oi")])

    tools = chat.calls[0]["tools"]
    names = {tool["function"]["name"] for tool in tools}
    assert "get_time" in names
    assert "open_app" in names
    assert all(tool["type"] == "function" for tool in tools)


def test_chamada_de_ferramenta_passa_pelo_registro_e_volta_ao_modelo() -> None:
    chat = FakeChat(_call("get_time", {}), _text("São 09:30."))
    engine = _engine(chat)

    events = _run(engine, [Message(role="user", content="que horas são?")])

    assert events == [TextDelta("São 09:30."), Done()]
    second_round = chat.calls[1]["messages"]
    tool_result = second_round[-1]
    assert tool_result.role == "tool"
    assert tool_result.tool_name == "get_time"
    assert tool_result.content == "09:30"


def test_ferramenta_recusada_volta_como_erro_ao_modelo() -> None:
    chat = FakeChat(_call("open_app", {"name": "calculadora"}), _text("Não consegui."))
    engine = _engine(chat)

    _run(engine, [Message(role="user", content="abre a calculadora")])

    tool_result = chat.calls[1]["messages"][-1]
    assert tool_result.role == "tool"
    assert tool_result.content.startswith("erro:")


def test_chamada_de_ferramenta_inexistente_nao_executa_nada() -> None:
    chat = FakeChat(_call("apagar_tudo", {}), _text("Não existe."))
    engine = _engine(chat)

    _run(engine, [Message(role="user", content="apaga tudo")])

    tool_result = chat.calls[1]["messages"][-1]
    assert tool_result.content.startswith("erro:")


def test_ollama_fora_do_ar_vira_engine_unavailable_com_orientacao() -> None:
    chat = FakeChat(httpx.ConnectError("recusada"))
    engine = _engine(chat)

    with pytest.raises(EngineUnavailable, match="abra o app do Ollama"):
        _run(engine, [Message(role="user", content="oi")])


def test_modelo_nao_baixado_mostra_o_comando_de_download() -> None:
    chat = FakeChat(ollama.ResponseError("model not found", status_code=404))
    engine = _engine(chat)

    with pytest.raises(EngineUnavailable, match="ollama pull gemma4:e4b"):
        _run(engine, [Message(role="user", content="oi")])


def test_modelo_sem_suporte_a_ferramentas_vira_engine_unavailable() -> None:
    chat = FakeChat(ollama.ResponseError("registry.ollama.ai/x does not support tools", 400))
    engine = _engine(chat)

    with pytest.raises(EngineUnavailable, match="não suporta ferramentas"):
        _run(engine, [Message(role="user", content="oi")])


def test_gemma_nunca_levanta_quota_exceeded() -> None:
    # Motor local não tem cota: qualquer erro é indisponibilidade, nunca limite de uso.
    chat = FakeChat(ollama.ResponseError("too many requests", status_code=429))
    engine = _engine(chat)

    with pytest.raises(EngineUnavailable) as info:
        _run(engine, [Message(role="user", content="oi")])

    assert not isinstance(info.value, EngineQuotaExceeded)


def test_laco_de_ferramentas_tem_limite() -> None:
    chat = FakeChat(*[_call("get_time", {}) for _ in range(20)])
    engine = _engine(chat)

    with pytest.raises(EngineUnavailable, match="limite de chamadas"):
        _run(engine, [Message(role="user", content="oi")])


def test_sem_mensagens_levanta_erro_sem_chamar_o_ollama() -> None:
    chat = FakeChat()
    engine = _engine(chat)

    with pytest.raises(ValueError):
        _run(engine, [])
    assert chat.calls == []


@pytest.mark.parametrize("url", ["http://192.168.0.10:11434", "https://ollama.example.com"])
def test_endereco_remoto_do_ollama_e_rejeitado(url: str) -> None:
    with pytest.raises(ConfigError, match="localhost"):
        GemmaEngine(system_prompt=PERSONA, registry=_registry(), url=url)


def test_configure_tambem_rejeita_endereco_remoto() -> None:
    engine = GemmaEngine(system_prompt=PERSONA, registry=_registry())

    with pytest.raises(ConfigError):
        engine.configure(model=MODEL, url="http://10.0.0.5:11434")


def test_endereco_local_e_aceito() -> None:
    engine = GemmaEngine(system_prompt=PERSONA, registry=_registry(), url="http://127.0.0.1:11434")

    assert engine.url == "http://127.0.0.1:11434"
