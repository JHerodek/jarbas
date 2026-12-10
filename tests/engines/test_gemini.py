import asyncio
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from google.genai import errors, types

from jarbas.engines.base import (
    Done,
    EngineQuotaExceeded,
    EngineUnavailable,
    Message,
    TextDelta,
)
from jarbas.engines.gemini import GEMINI_API_KEY_ENV, GeminiEngine
from jarbas.tools.basic import build_basic_tools
from jarbas.tools.files import build_file_tools
from jarbas.tools.registry import ToolRegistry

PERSONA = "Você é um mordomo formal."
MODEL = "modelo-de-teste"


class FakeModels:
    """Substitui `client.models`: devolve respostas prontas e registra as chamadas."""

    def __init__(self, *responses: Any) -> None:
        self._responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class FakeClient:
    def __init__(self, *responses: Any) -> None:
        self.models = FakeModels(*responses)


def _text(text: str) -> types.GenerateContentResponse:
    return types.GenerateContentResponse(
        candidates=[
            types.Candidate(content=types.Content(role="model", parts=[types.Part(text=text)]))
        ]
    )


def _call(name: str, args: dict[str, Any]) -> types.GenerateContentResponse:
    return types.GenerateContentResponse(
        candidates=[
            types.Candidate(
                content=types.Content(
                    role="model",
                    parts=[types.Part(function_call=types.FunctionCall(name=name, args=args))],
                )
            )
        ]
    )


def _registry(folder: Path) -> ToolRegistry:
    registry = build_basic_tools(
        ToolRegistry(),
        now=lambda: datetime(2026, 12, 10, 9, 30),
        apps={"notas": "C:/Apps/notas.exe"},
        launch=lambda argv: None,
    )
    return build_file_tools(registry, [folder])


async def _collect(engine: GeminiEngine, messages: list[Message]) -> list[Any]:
    return [event async for event in engine.reply(messages, [])]


def test_resposta_de_texto_termina_com_done(tmp_path: Path) -> None:
    client = FakeClient(_text("Boa noite, senhor."))
    engine = GeminiEngine(PERSONA, _registry(tmp_path), model=MODEL, client=client)  # type: ignore[arg-type]

    events = asyncio.run(_collect(engine, [Message("user", "oi")]))

    assert events == [TextDelta("Boa noite, senhor."), Done()]
    call = client.models.calls[0]
    assert call["model"] == MODEL
    assert call["config"].system_instruction == PERSONA
    assert call["config"].automatic_function_calling.disable is True


def test_ferramentas_do_registro_viram_declaracoes(tmp_path: Path) -> None:
    client = FakeClient(_text("ok"))
    engine = GeminiEngine(PERSONA, _registry(tmp_path), model=MODEL, client=client)  # type: ignore[arg-type]

    asyncio.run(_collect(engine, [Message("user", "oi")]))

    declarations = client.models.calls[0]["config"].tools[0].function_declarations
    names = {d.name for d in declarations}
    assert names == {"get_time", "open_app", "list_dir", "read_file", "write_file"}
    open_app = next(d for d in declarations if d.name == "open_app")
    assert open_app.parameters_json_schema["required"] == ["name"]


def test_chamada_de_ferramenta_passa_pelo_registro_e_volta_ao_modelo(tmp_path: Path) -> None:
    client = FakeClient(_call("get_time", {}), _text("São 09:30, senhor."))
    engine = GeminiEngine(PERSONA, _registry(tmp_path), model=MODEL, client=client)  # type: ignore[arg-type]

    events = asyncio.run(_collect(engine, [Message("user", "que horas são?")]))

    assert events == [TextDelta("São 09:30, senhor."), Done()]
    second_call_contents = client.models.calls[1]["contents"]
    tool_reply = second_call_contents[-1].parts[0].function_response
    assert tool_reply.name == "get_time"
    assert tool_reply.response == {"result": "09:30"}


def test_ferramenta_recusada_volta_como_erro_ao_modelo(tmp_path: Path) -> None:
    client = FakeClient(_call("open_app", {"name": "cmd"}), _text("Não posso abrir isso."))
    engine = GeminiEngine(PERSONA, _registry(tmp_path), model=MODEL, client=client)  # type: ignore[arg-type]

    asyncio.run(_collect(engine, [Message("user", "abre o cmd")]))

    tool_reply = client.models.calls[1]["contents"][-1].parts[0].function_response
    assert "não permitido" in tool_reply.response["error"]


def test_chamada_de_ferramenta_inexistente_nao_executa_nada(tmp_path: Path) -> None:
    client = FakeClient(_call("apagar_tudo", {}), _text("não encontrei"))
    engine = GeminiEngine(PERSONA, _registry(tmp_path), model=MODEL, client=client)  # type: ignore[arg-type]

    asyncio.run(_collect(engine, [Message("user", "apaga tudo")]))

    tool_reply = client.models.calls[1]["contents"][-1].parts[0].function_response
    assert "desconhecida" in tool_reply.response["error"]


def test_erro_de_cota_vira_engine_quota_exceeded(tmp_path: Path) -> None:
    quota = errors.ClientError(
        429, {"error": {"code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED"}}
    )
    engine = GeminiEngine(PERSONA, _registry(tmp_path), model=MODEL, client=FakeClient(quota))  # type: ignore[arg-type]

    with pytest.raises(EngineQuotaExceeded):
        asyncio.run(_collect(engine, [Message("user", "oi")]))


def test_outro_erro_da_api_vira_engine_unavailable(tmp_path: Path) -> None:
    erro = errors.ServerError(
        500, {"error": {"code": 500, "message": "falha", "status": "INTERNAL"}}
    )
    engine = GeminiEngine(PERSONA, _registry(tmp_path), model=MODEL, client=FakeClient(erro))  # type: ignore[arg-type]

    with pytest.raises(EngineUnavailable, match="código 500"):
        asyncio.run(_collect(engine, [Message("user", "oi")]))


def test_laco_de_ferramentas_tem_limite(tmp_path: Path) -> None:
    respostas = [_call("get_time", {}) for _ in range(20)]
    engine = GeminiEngine(PERSONA, _registry(tmp_path), model=MODEL, client=FakeClient(*respostas))  # type: ignore[arg-type]

    with pytest.raises(EngineUnavailable, match="limite de chamadas"):
        asyncio.run(_collect(engine, [Message("user", "oi")]))


def test_sem_chave_no_ambiente_falha_sem_chamar_a_api(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(GEMINI_API_KEY_ENV, raising=False)
    engine = GeminiEngine(PERSONA, _registry(tmp_path), model=MODEL)

    with pytest.raises(EngineUnavailable, match="GEMINI_API_KEY"):
        asyncio.run(_collect(engine, [Message("user", "oi")]))


def test_sem_modelo_configurado_falha_antes_de_chamar_a_api(tmp_path: Path) -> None:
    client = FakeClient(_text("não deve chegar"))
    engine = GeminiEngine(PERSONA, _registry(tmp_path), model="", client=client)  # type: ignore[arg-type]

    with pytest.raises(EngineUnavailable, match="modelo do Gemini"):
        asyncio.run(_collect(engine, [Message("user", "oi")]))
    assert client.models.calls == []


def test_erro_de_rede_vira_engine_unavailable_para_o_roteador_seguir(tmp_path: Path) -> None:
    # Sem internet o SDK lança erro de transporte (httpx), que não é `APIError`.
    import httpx

    erro = httpx.ConnectError("Connection refused")
    engine = GeminiEngine(PERSONA, _registry(tmp_path), model=MODEL, client=FakeClient(erro))  # type: ignore[arg-type]

    with pytest.raises(EngineUnavailable):
        asyncio.run(_collect(engine, [Message("user", "oi")]))
