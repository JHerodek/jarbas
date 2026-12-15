"""Motor ChatGPT (FU-T17): conversão para a API Responses, fluxo SSE, 401, 429 e rede."""

from __future__ import annotations

import json
from typing import Any

import chatgpt_falso as falso
import httpx
import pytest
from openjarvis.core.types import Message, Role, ToolCall
from openjarvis.engine._base import EngineConnectionError

from alfred.engines import chatgpt as motor
from alfred.engines.chatgpt import ChatGPTEngine, ErroChatGPT

ESQUEMA = {
    "type": "function",
    "function": {
        "name": "listar_emails",
        "description": "Lista e-mails.",
        "parameters": {"type": "object", "properties": {"n": {"type": "integer"}}},
    },
}


def _sse(*eventos: dict[str, Any]) -> bytes:
    return "".join(f"data: {json.dumps(e)}\n\n" for e in eventos).encode()


TEXTO = _sse(
    {"type": "response.output_text.delta", "delta": "Olá, "},
    {"type": "response.output_text.delta", "delta": "mundo."},
    {
        "type": "response.completed",
        "response": {"usage": {"input_tokens": 10, "output_tokens": 4, "total_tokens": 14}},
    },
)
CHAMADA = _sse(
    {
        "type": "response.output_item.done",
        "item": {
            "type": "function_call",
            "call_id": "call_1",
            "name": "listar_emails",
            "arguments": '{"n": 3}',
        },
    },
    {"type": "response.completed", "response": {"usage": {}}},
)


def _mensagens() -> list[Message]:
    return [
        Message(role=Role.SYSTEM, content="Você é o Alfred."),
        Message(role=Role.USER, content="Oi"),
        Message(
            role=Role.ASSISTANT,
            content="",
            tool_calls=[ToolCall(id="c1", name="listar_emails", arguments='{"n": 1}')],
        ),
        Message(role=Role.TOOL, content="3 e-mails", tool_call_id="c1", name="listar_emails"),
    ]


def test_mensagens_viram_instructions_e_input() -> None:
    instrucoes, entrada = motor.mensagens_para_entrada(_mensagens())
    assert instrucoes == "Você é o Alfred."
    assert entrada == [
        {"role": "user", "content": "Oi"},
        {
            "type": "function_call",
            "call_id": "c1",
            "name": "listar_emails",
            "arguments": '{"n": 1}',
        },
        {"type": "function_call_output", "call_id": "c1", "output": "3 e-mails"},
    ]
    assert all(item.get("role") != "system" for item in entrada)


def test_corpo_segue_as_regras_do_preview() -> None:
    corpo = motor.montar_corpo(_mensagens(), model="gpt-x", tools=[ESQUEMA])
    assert corpo["store"] is False and corpo["stream"] is True
    assert corpo["tools"] == [
        {
            "type": "function",
            "name": "listar_emails",
            "description": "Lista e-mails.",
            "parameters": ESQUEMA["function"]["parameters"],
        }
    ]
    assert not (motor.CAMPOS_PROIBIDOS & corpo.keys())


def test_resposta_de_texto_e_uso() -> None:
    saida = motor.consumir_resposta(iter(TEXTO.decode().splitlines()), modelo="gpt-x")
    assert saida["content"] == "Olá, mundo."
    assert saida["usage"] == {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14}
    assert "tool_calls" not in saida and saida["finish_reason"] == "stop"


def test_resposta_com_chamada_de_ferramenta() -> None:
    saida = motor.consumir_resposta(iter(CHAMADA.decode().splitlines()), modelo="gpt-x")
    assert saida["tool_calls"] == [
        {"id": "call_1", "name": "listar_emails", "arguments": '{"n": 3}'}
    ]
    assert saida["finish_reason"] == "tool_calls"


def test_fluxo_que_falha_ou_nao_termina_vira_erro() -> None:
    falhou = _sse({"type": "response.failed", "response": {"error": {"code": "rate"}}})
    with pytest.raises(ErroChatGPT, match="rate"):
        motor.consumir_resposta(iter(falhou.decode().splitlines()), modelo="m")
    incompleto = _sse({"type": "response.output_text.delta", "delta": "x"})
    with pytest.raises(ErroChatGPT):
        motor.consumir_resposta(iter(incompleto.decode().splitlines()), modelo="m")


def _motor(
    tratar: Any, tokens: list[tuple[bool, str]] | None = None
) -> tuple[ChatGPTEngine, list[bool]]:
    pedidos_de_renovacao: list[bool] = []

    def provedor(renovar: bool) -> str:
        pedidos_de_renovacao.append(renovar)
        return falso.ACCESS if not renovar else "token-renovado"

    cliente = httpx.Client(transport=httpx.MockTransport(tratar))
    return ChatGPTEngine(provedor, cliente=cliente), pedidos_de_renovacao


def test_generate_envia_bearer_e_corpo_sem_campos_proibidos() -> None:
    vistos: list[httpx.Request] = []

    def tratar(pedido: httpx.Request) -> httpx.Response:
        vistos.append(pedido)
        return httpx.Response(200, content=TEXTO)

    engine, _ = _motor(tratar)
    saida = engine.generate(
        _mensagens(), model="gpt-x", temperature=0.2, max_tokens=50, tools=[ESQUEMA]
    )
    assert saida["content"] == "Olá, mundo."
    pedido = vistos[0]
    assert str(pedido.url) == motor.URL_RESPOSTAS
    assert pedido.headers["authorization"] == f"Bearer {falso.ACCESS}"
    corpo = json.loads(pedido.content)
    assert "temperature" not in corpo and "max_output_tokens" not in corpo
    assert corpo["store"] is False and corpo["stream"] is True


def test_401_renova_o_token_uma_vez_e_repete() -> None:
    chamadas: list[str] = []

    def tratar(pedido: httpx.Request) -> httpx.Response:
        chamadas.append(pedido.headers["authorization"])
        if len(chamadas) == 1:
            return httpx.Response(401, json={"error": "expirado"})
        return httpx.Response(200, content=TEXTO)

    engine, renovacoes = _motor(tratar)
    assert engine.generate(_mensagens(), model="m")["content"] == "Olá, mundo."
    assert renovacoes == [False, True]
    assert chamadas == [f"Bearer {falso.ACCESS}", "Bearer token-renovado"]


def test_401_depois_de_renovar_nao_entra_em_laco() -> None:
    engine, _ = _motor(lambda _p: httpx.Response(401, json={}))
    with pytest.raises(ErroChatGPT) as erro:
        engine.generate(_mensagens(), model="m")
    assert erro.value.status_code == 401


def test_429_carrega_status_para_o_roteador_e_nao_vaza_token() -> None:
    engine, _ = _motor(lambda _p: httpx.Response(429, text=f"eco {falso.ACCESS}"))
    with pytest.raises(ErroChatGPT) as erro:
        engine.generate(_mensagens(), model="m")
    assert erro.value.status_code == 429
    assert falso.ACCESS not in str(erro.value)
    from alfred.engines.router import e_falha_recuperavel

    assert e_falha_recuperavel(erro.value)


def test_rede_fora_vira_erro_de_conexao() -> None:
    def cair(_p: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"falhou com {falso.ACCESS}")

    engine, _ = _motor(cair)
    with pytest.raises(EngineConnectionError) as erro:
        engine.generate(_mensagens(), model="m")
    assert falso.ACCESS not in str(erro.value)


def test_list_models_traz_so_os_visiveis_na_ordem_do_servidor() -> None:
    corpo = {
        "models": [
            {"slug": "b", "visibility": "list"},
            {"slug": "oculto", "visibility": "hide"},
            {"slug": "a", "visibility": "list"},
        ]
    }
    engine, _ = _motor(lambda _p: httpx.Response(200, json=corpo))
    assert engine.list_models() == ["b", "a"]
    assert engine.health() is True


def test_close_nao_fecha_o_cliente_de_quem_chamou() -> None:
    cliente = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200)))
    ChatGPTEngine(lambda _renovar: "t", cliente=cliente).close()
    assert not cliente.is_closed

    proprio = ChatGPTEngine(lambda _renovar: "t")
    proprio.close()
    assert proprio._cliente.is_closed


def test_stream_roda_o_pedido_fora_do_laco_de_eventos() -> None:
    import asyncio
    import threading

    threads: list[int] = []

    def atender(_: httpx.Request) -> httpx.Response:
        threads.append(threading.get_ident())
        return httpx.Response(200, content=TEXTO)

    cliente = httpx.Client(transport=httpx.MockTransport(atender))
    engine = ChatGPTEngine(lambda _renovar: "t", cliente=cliente)

    async def coletar() -> tuple[str, int]:
        partes = [p async for p in engine.stream(_mensagens(), model="m")]
        return "".join(partes), threading.get_ident()

    texto, thread_do_laco = asyncio.run(coletar())
    assert texto == "Olá, mundo."
    assert threads and threads[0] != thread_do_laco
