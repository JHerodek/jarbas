"""F9-T13: motor local pelo Foundry Local (spec foundry-local, AC001–AC006).

O servidor é simulado com `httpx.MockTransport` e o CLI por uma função: nada chama o
Foundry real.
"""

import asyncio
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest

from jarbas.engines.base import Done, EngineEvent, EngineUnavailable, Message, TextDelta
from jarbas.engines.local import (
    ANSWER_NOW,
    EMPTY_ANSWER,
    NO_THINK,
    REPEATED_CALL,
    LocalEngine,
    find_local_url,
    find_variant,
    strip_thinking,
)
from jarbas.tools.registry import ToolError, ToolRegistry

STATUS = "│ Service │ Web URLs │ http://127.0.0.1:56379 │\n│ Public │ http://10.0.0.5:80 │"
LOAD = "● success: Loaded 'qwen3-4b' (GPU variant 'qwen3-4b-generic-gpu:2') into memory."


class _Cli:
    def __init__(self, status: str = STATUS, load: str = LOAD) -> None:
        self.calls: list[list[str]] = []
        self.status = status
        self.load = load

    def __call__(self, args: list[str]) -> str:
        self.calls.append(args)
        return self.status if args == ["status"] else self.load


def _answer(message: dict[str, Any]) -> dict[str, Any]:
    return {"choices": [{"message": message, "finish_reason": "stop"}]}


def _client(
    answers: list[dict[str, Any]], seen: list[dict[str, Any]], status: int = 200
) -> httpx.AsyncClient:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append({"url": str(request.url), **json.loads(request.content)})
        return httpx.Response(status, json=answers.pop(0) if answers else {"error": "x"})

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def _registry(log: list[str]) -> ToolRegistry:
    registry = ToolRegistry()

    @registry.register("Procura texto nos arquivos.")
    def search_text(query: str, file_pattern: str = "") -> str:
        log.append(f"{query}|{file_pattern}")
        return "notas/a.md:1: reuniao"

    return registry


def _collect(engine: LocalEngine, text: str = "procure reuniao") -> list[EngineEvent]:
    async def run() -> list[EngineEvent]:
        return [event async for event in engine.reply([Message("user", text)], [])]

    return asyncio.run(run())


def _engine(
    client: httpx.AsyncClient,
    cli: Callable[[list[str]], str] | None = None,
    registry: ToolRegistry | None = None,
    model: str = "qwen3-4b",
    url: str = "",
) -> LocalEngine:
    return LocalEngine(
        "Você é o Jarbas.",
        registry or ToolRegistry(),
        model=model,
        url=url,
        cli=cli or _Cli(),
        client=client,
    )


def test_pedido_leva_modelo_sistema_ferramentas_e_temperatura() -> None:
    seen: list[dict[str, Any]] = []
    client = _client([_answer({"content": "Olá"})], seen)
    events = _collect(_engine(client, registry=_registry([])))

    assert events == [TextDelta("Olá"), Done()]
    body = seen[0]
    assert body["url"] == "http://127.0.0.1:56379/v1/chat/completions"
    assert body["model"] == "qwen3-4b-generic-gpu:2"
    assert body["messages"][0] == {"role": "system", "content": "Você é o Jarbas."}
    assert body["temperature"] == 0.2
    assert body["tools"][0]["function"]["name"] == "search_text"
    assert body["stream"] is False


def test_chamada_de_ferramenta_roda_pelo_registro_e_volta_com_id() -> None:
    log: list[str] = []
    seen: list[dict[str, Any]] = []
    call = {
        "id": "call_1",
        "type": "function",
        "function": {
            "name": "search_text",
            "arguments": '{"query": "reuniao", "file_pattern": "**/*.md"}',
        },
    }
    client = _client(
        [_answer({"content": "\n", "tool_calls": [call]}), _answer({"content": "Achei 1."})],
        seen,
    )
    events = _collect(_engine(client, registry=_registry(log)))

    assert log == ["reuniao|**/*.md"]
    assert events == [TextDelta("Achei 1."), Done()]
    tool_message = seen[1]["messages"][-2]
    assert tool_message == {
        "role": "tool",
        "tool_call_id": "call_1",
        "name": "search_text",
        "content": "notas/a.md:1: reuniao /no_think",
    }
    assert seen[1]["messages"][-3]["tool_calls"] == [call]
    # Tudo certo: a rodada seguinte vai sem ferramentas e pede a resposta (F9-T15).
    assert "tools" not in seen[1]
    assert seen[1]["messages"][-1] == {"role": "user", "content": f"{ANSWER_NOW} {NO_THINK}"}


def test_argumentos_invalidos_voltam_como_erro_ao_modelo() -> None:
    seen: list[dict[str, Any]] = []
    call = {"id": "c", "function": {"name": "search_text", "arguments": "{quebrado"}}
    client = _client(
        [_answer({"content": "", "tool_calls": [call]}), _answer({"content": "ok"})], seen
    )
    _collect(_engine(client, registry=_registry([])))
    assert seen[1]["messages"][-1]["content"].startswith("erro:")


def test_qwen3_recebe_no_think_e_raciocinio_nao_aparece() -> None:
    seen: list[dict[str, Any]] = []
    answer = {"content": "<think>pensando</think>\nMaçã", "reasoning_content": "muito texto"}
    client = _client([_answer(answer)], seen)
    events = _collect(_engine(client))

    assert seen[0]["messages"][-1]["content"].endswith(NO_THINK)
    assert events == [TextDelta("Maçã"), Done()]


def test_outro_modelo_nao_recebe_no_think() -> None:
    seen: list[dict[str, Any]] = []
    client = _client([_answer({"content": "ok"})], seen)
    _collect(_engine(client, model="phi-4-mini", cli=_Cli(load="ok")))
    assert NO_THINK not in seen[0]["messages"][-1]["content"]
    assert seen[0]["model"] == "phi-4-mini"


def test_endereco_e_variante_vem_do_cli_uma_vez_so() -> None:
    cli = _Cli()
    seen: list[dict[str, Any]] = []
    engine = _engine(_client([_answer({"content": "a"}), _answer({"content": "b"})], seen), cli)
    _collect(engine)
    _collect(engine)
    assert cli.calls == [["status"], ["model", "load", "qwen3-4b"]]


def test_endereco_configurado_dispensa_o_status() -> None:
    cli = _Cli()
    seen: list[dict[str, Any]] = []
    engine = _engine(_client([_answer({"content": "a"})], seen), cli, url="http://localhost:5000/")
    _collect(engine)
    assert seen[0]["url"] == "http://localhost:5000/v1/chat/completions"
    assert ["status"] not in cli.calls


def test_saida_do_cli_so_aceita_endereco_local() -> None:
    assert find_local_url("Public http://10.0.0.5:80 e nada mais") is None
    assert find_local_url(STATUS) == "http://127.0.0.1:56379"
    assert find_variant(LOAD) == "qwen3-4b-generic-gpu:2"
    assert find_variant("sem variante") is None
    assert strip_thinking("<think>a\nb") == ""


def test_status_sem_endereco_avisa_fora_do_ar() -> None:
    engine = _engine(_client([], []), _Cli(status="Service State Stopped"))
    with pytest.raises(EngineUnavailable, match="fora do ar"):
        _collect(engine)


def test_modelo_nao_baixado_avisa_com_o_comando() -> None:
    engine = _engine(_client([], []), _Cli(load="● error: model not found in cache"))
    with pytest.raises(EngineUnavailable, match="foundry model download qwen3-4b"):
        _collect(engine)


def test_servidor_caiu_esquece_endereco_e_descobre_de_novo() -> None:
    cli = _Cli()

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("recusado", request=request)

    engine = _engine(httpx.AsyncClient(transport=httpx.MockTransport(handler)), cli)
    with pytest.raises(EngineUnavailable, match="fora do ar"):
        _collect(engine)
    with pytest.raises(EngineUnavailable):
        _collect(engine)
    assert cli.calls.count(["status"]) == 2


def test_modelo_desconhecido_no_servidor_avisa() -> None:
    seen: list[dict[str, Any]] = []
    client = _client([{"error": {"message": "Model not found"}}], seen, status=400)
    with pytest.raises(EngineUnavailable, match="foundry model download"):
        _collect(_engine(client))


def test_foundry_nao_instalado(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from jarbas.engines import local

    monkeypatch.setattr(local.shutil, "which", lambda name: None)
    with pytest.raises(EngineUnavailable, match="winget install Microsoft.FoundryLocal"):
        local.run_foundry(["status"])


def _search_call(call_id: str, arguments: str) -> dict[str, Any]:
    return {"id": call_id, "function": {"name": "search_text", "arguments": arguments}}


def test_com_erro_pode_tentar_de_novo_mas_repeticao_e_freada() -> None:
    seen: list[dict[str, Any]] = []
    wrong = _search_call("a", '{"query": "reuniao", "pasta": "x"}')
    again = _search_call("b", '{ "pasta":"x", "query":"reuniao" }')
    client = _client(
        [
            _answer({"content": "", "tool_calls": [wrong]}),
            _answer({"content": "", "tool_calls": [again]}),
            _answer({"content": "Não achei."}),
        ],
        seen,
    )
    events = _collect(_engine(client, registry=_registry([])))

    assert events == [TextDelta("Não achei."), Done()]
    assert seen[0]["messages"][-1]["role"] == "user"
    # Depois do erro a segunda rodada ainda tem ferramentas.
    assert "tools" in seen[1]
    last = seen[2]
    assert "tools" not in last
    assert last["messages"][-2]["content"].startswith(REPEATED_CALL)
    assert last["messages"][-1] == {"role": "user", "content": f"{ANSWER_NOW} {NO_THINK}"}


def test_limite_de_tokens_por_rodada_e_400() -> None:
    seen: list[dict[str, Any]] = []
    _collect(_engine(_client([_answer({"content": "ok"})], seen)))
    assert seen[0]["max_tokens"] == 400


def test_resposta_vazia_vira_aviso() -> None:
    client = _client([_answer({"content": "\n", "reasoning_content": "pensei"})], [])
    with pytest.raises(EngineUnavailable, match="resposta vazia"):
        _collect(_engine(client))
    assert "vazia" in EMPTY_ANSWER


def test_ia_local_recebe_so_as_ferramentas_do_assunto() -> None:
    registry = _registry([])

    @registry.register("Abre um site.")
    def open_website(site: str) -> str:
        return site

    seen: list[dict[str, Any]] = []
    _collect(_engine(_client([_answer({"content": "ok"})], seen), registry=registry))
    assert [t["function"]["name"] for t in seen[0]["tools"]] == ["search_text"]


def test_probe_devolve_ferramenta_argumentos_e_tokens() -> None:
    seen: list[dict[str, Any]] = []
    answer = _answer({"content": "", "tool_calls": [_search_call("a", '{"query": "reuniao"}')]})
    answer["usage"] = {"prompt_tokens": 1453, "completion_tokens": 27}
    engine = _engine(_client([answer], seen), registry=_registry([]))

    result = asyncio.run(engine.probe("procure reuniao nos arquivos"))

    assert result.tool == "search_text"
    assert result.args == {"query": "reuniao"}
    assert (result.prompt_tokens, result.completion_tokens) == (1453, 27)
    assert result.seconds >= 0
    assert "tools" in seen[0]


def test_probe_sem_ferramenta_devolve_tool_vazio_e_tokens_zerados() -> None:
    client = _client([_answer({"content": "Oi!"})], [])
    result = asyncio.run(_engine(client).probe("me conte uma piada"))

    assert (result.tool, result.args) == ("", {})
    assert (result.prompt_tokens, result.completion_tokens) == (0, 0)


def test_probe_nao_executa_a_ferramenta_e_faz_uma_rodada_so() -> None:
    def boom(query: str) -> str:
        raise AssertionError("probe não pode executar ferramenta")

    registry = ToolRegistry()
    registry.register("Procura texto.")(boom)
    seen: list[dict[str, Any]] = []
    answer = _answer({"content": "", "tool_calls": [_search_call("a", '{"query": "x"}')]})
    engine = _engine(_client([answer], seen), registry=registry)

    result = asyncio.run(engine.probe("procure x"))

    assert result.tool == "search_text"
    assert len(seen) == 1


def test_probe_qwen3_recebe_no_think_e_pedido_sem_historico() -> None:
    seen: list[dict[str, Any]] = []
    client = _client([_answer({"content": "Oi"})], seen)
    asyncio.run(_engine(client).probe("oi"))

    messages = seen[0]["messages"]
    assert [m["role"] for m in messages] == ["system", "user"]
    assert messages[-1]["content"] == f"oi {NO_THINK}"


def test_historico_curto_manda_so_as_ultimas_mensagens() -> None:
    seen: list[dict[str, Any]] = []
    engine = LocalEngine(
        "Você é o Jarbas.",
        ToolRegistry(),
        model="phi-4-mini",
        cli=_Cli(),
        client=_client([_answer({"content": "ok"})], seen),
        history_messages=12,
    )
    messages = [Message("user", f"m{i}") for i in range(19)] + [Message("user", "última")]

    _collect_messages(engine, messages)

    sent = seen[0]["messages"]
    assert len(sent) == 13  # sistema + 12
    assert sent[1]["content"] == "m8"
    assert sent[-1]["content"] == "última"


def test_mesmo_assunto_manda_o_mesmo_sistema_e_as_mesmas_ferramentas() -> None:
    registry = _registry([])

    @registry.register("Abre um site.")
    def open_website(site: str) -> str:
        return site

    seen: list[dict[str, Any]] = []
    engine = _engine(
        _client([_answer({"content": "a"}), _answer({"content": "b"})], seen),
        registry=registry,
    )
    _collect(engine, "procure reuniao nos arquivos")
    _collect(engine, "procure contrato nos arquivos")

    assert seen[0]["messages"][0] == seen[1]["messages"][0]
    assert seen[0]["tools"] == seen[1]["tools"]


def _collect_messages(engine: LocalEngine, messages: list[Message]) -> list[EngineEvent]:
    async def run() -> list[EngineEvent]:
        return [event async for event in engine.reply(messages, [])]

    return asyncio.run(run())


def _failing_registry(log: list[str]) -> ToolRegistry:
    registry = ToolRegistry()

    @registry.register("Procura texto nos arquivos.")
    def search_text(query: str) -> str:
        log.append(query)
        raise ToolError(f"pasta não permitida para {query}")

    return registry


def test_erro_depois_acerto_responde_com_o_resultado() -> None:
    log: list[str] = []
    registry = _registry(log)
    seen: list[dict[str, Any]] = []
    client = _client(
        [
            _answer({"content": "", "tool_calls": [_search_call("a", '{"pasta": "x"}')]}),
            _answer({"content": "", "tool_calls": [_search_call("b", '{"query": "reuniao"}')]}),
            _answer({"content": "Achei na nota."}),
        ],
        seen,
    )

    events = _collect(_engine(client, registry=registry))

    assert events == [TextDelta("Achei na nota."), Done()]
    assert log == ["reuniao|"]
    assert "tools" not in seen[2]  # depois do acerto, a rodada seguinte vai sem ferramentas


def test_dois_erros_seguidos_pedem_explicacao_sem_terceira_chamada() -> None:
    log: list[str] = []
    seen: list[dict[str, Any]] = []
    client = _client(
        [
            _answer({"content": "", "tool_calls": [_search_call("a", '{"query": "um"}')]}),
            _answer({"content": "", "tool_calls": [_search_call("b", '{"query": "dois"}')]}),
            _answer({"content": "Não consegui acessar a pasta."}),
        ],
        seen,
    )

    events = _collect(_engine(client, registry=_failing_registry(log)))

    assert events == [TextDelta("Não consegui acessar a pasta."), Done()]
    assert log == ["um", "dois"]  # o registro é chamado só duas vezes
    assert "tools" in seen[1]  # a segunda rodada ainda tem ferramentas
    assert "tools" not in seen[2]  # a terceira vai sem ferramentas
    assert seen[2]["messages"][-1] == {"role": "user", "content": f"{ANSWER_NOW} {NO_THINK}"}
