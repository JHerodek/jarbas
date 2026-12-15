"""Motor OpenAI por chave de API (FU-T17): chave guardada, motor, rotas e modelos."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from openjarvis.core.types import Message, Role
from openjarvis.engine._base import EngineConnectionError

from alfred.engines.chatgpt import ErroChatGPT
from alfred.openai_chave import (
    CHAVE_GUARDADA,
    MENSAGEM_RECUSADA,
    GerenteOpenAI,
    registrar_rotas_openai,
)
from alfred.storage.db import abrir, caminho_banco, ler_settings
from alfred.storage.migrate import migrar

CHAVE = "sk-teste-0123456789abcdefghij"
ORIGEM = "http://127.0.0.1:8765"
CABECALHO = {"Origin": ORIGEM}
RESPOSTA = (
    b'data: {"type":"response.output_text.delta","delta":"Oi"}\n\n'
    b'data: {"type":"response.completed","response":{"usage":{}}}\n\n'
)


class Mundo:
    def __init__(self, pasta: Path, ambiente: dict[str, str] | None = None) -> None:
        self.caminho = caminho_banco(pasta)
        conexao = abrir(self.caminho)
        migrar(conexao)
        conexao.close()
        self.pedidos: list[httpx.Request] = []
        self.resposta: Callable[[httpx.Request], httpx.Response] = lambda _: httpx.Response(
            200, content=RESPOSTA
        )
        cliente = httpx.Client(transport=httpx.MockTransport(self._atender))
        self.gerente = GerenteOpenAI(
            lambda: abrir(self.caminho), ambiente=ambiente or {}, cliente=cliente
        )

    def _atender(self, pedido: httpx.Request) -> httpx.Response:
        self.pedidos.append(pedido)
        return self.resposta(pedido)

    def guardado(self) -> dict[str, str]:
        conexao = abrir(self.caminho)
        try:
            return dict(ler_settings(conexao))
        finally:
            conexao.close()


@pytest.fixture
def mundo(tmp_path: Path) -> Mundo:
    return Mundo(tmp_path)


def _conversa() -> list[Message]:
    return [Message(role=Role.USER, content="Oi")]


def test_chave_guardada_vai_como_bearer_e_o_corpo_e_o_da_api_responses(mundo: Mundo) -> None:
    mundo.gerente.gravar_chave(CHAVE)
    resposta = mundo.gerente.criar_motor().generate(_conversa(), model="gpt-x")
    assert resposta["content"] == "Oi"
    pedido = mundo.pedidos[0]
    assert pedido.headers["Authorization"] == f"Bearer {CHAVE}"
    assert str(pedido.url) == "https://api.openai.com/v1/responses"
    corpo = json.loads(pedido.content)
    assert corpo["store"] is False and corpo["stream"] is True


def test_ambiente_tem_prioridade_sobre_a_chave_digitada(tmp_path: Path) -> None:
    do_ambiente = "sk-ambiente-0123456789abcdefgh"
    m = Mundo(tmp_path, {"OPENAI_API_KEY": do_ambiente})
    m.gerente.gravar_chave(CHAVE)
    assert m.gerente.chave() == do_ambiente
    estado = m.gerente.estado()
    assert estado["vem_do_ambiente"] is True
    assert estado["mascarada"] == "••••" + do_ambiente[-4:]


def test_sem_chave_o_motor_pede_a_chave(mundo: Mundo) -> None:
    with pytest.raises(ErroChatGPT, match="Falta a chave da OpenAI"):
        mundo.gerente.criar_motor().generate(_conversa(), model="gpt-x")
    assert mundo.pedidos == []


def test_chave_recusada_nao_tenta_renovar_e_explica(mundo: Mundo) -> None:
    mundo.gerente.gravar_chave(CHAVE)
    mundo.resposta = lambda _: httpx.Response(401, json={"error": {"message": CHAVE}})
    with pytest.raises(ErroChatGPT) as erro:
        mundo.gerente.criar_motor().generate(_conversa(), model="gpt-x")
    assert str(erro.value) == MENSAGEM_RECUSADA
    assert CHAVE not in str(erro.value)
    assert len(mundo.pedidos) == 1


def test_lista_de_modelos_da_chave_traz_so_conversa(mundo: Mundo) -> None:
    mundo.gerente.gravar_chave(CHAVE)
    ids = [
        "text-embedding-3-small",
        "gpt-realtime",
        "gpt-image-1",
        "whisper-1",
        "gpt-b",
        "o3-mini",
        "gpt-a",
    ]
    mundo.resposta = lambda _: httpx.Response(200, json={"data": [{"id": i} for i in ids]})
    assert mundo.gerente.criar_motor().list_models() == ["gpt-a", "gpt-b", "o3-mini"]


def test_falha_de_rede_vira_erro_de_conexao(mundo: Mundo) -> None:
    mundo.gerente.gravar_chave(CHAVE)

    def cair(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("sem rede")

    mundo.resposta = cair
    with pytest.raises(EngineConnectionError):
        mundo.gerente.criar_motor().generate(_conversa(), model="gpt-x")


def test_gravar_recusa_chave_curta_ou_com_espaco(mundo: Mundo) -> None:
    from alfred.openai_chave import ErroChaveOpenAI

    with pytest.raises(ErroChaveOpenAI):
        mundo.gerente.gravar_chave("curta")
    with pytest.raises(ErroChaveOpenAI):
        mundo.gerente.gravar_chave("sk-com espaco 0123456789abcdef")
    assert CHAVE_GUARDADA not in mundo.guardado()


def _cliente_rotas(mundo: Mundo) -> TestClient:
    app = FastAPI()
    registrar_rotas_openai(app, mundo.gerente, origens=frozenset({ORIGEM}))
    return TestClient(app)


def test_rotas_nunca_devolvem_a_chave_inteira(mundo: Mundo) -> None:
    c = _cliente_rotas(mundo)
    textos = [
        c.put("/alfred/openai/chave", json={"valor": CHAVE}, headers=CABECALHO).text,
        c.get("/alfred/openai/estado").text,
        c.put("/alfred/openai/modelo", json={"modelo": "gpt-x"}, headers=CABECALHO).text,
    ]
    assert all(CHAVE not in t for t in textos)
    estado: dict[str, Any] = c.get("/alfred/openai/estado").json()
    assert estado["conectada"] is True and estado["mascarada"] == "••••" + CHAVE[-4:]
    assert estado["modelo"] == "gpt-x"
    assert mundo.guardado()[CHAVE_GUARDADA] == CHAVE


def test_remover_apaga_chave_e_modelo(mundo: Mundo) -> None:
    c = _cliente_rotas(mundo)
    c.put("/alfred/openai/chave", json={"valor": CHAVE}, headers=CABECALHO)
    c.put("/alfred/openai/modelo", json={"modelo": "gpt-x"}, headers=CABECALHO)
    assert c.delete("/alfred/openai/chave", headers=CABECALHO).status_code == 200
    assert c.get("/alfred/openai/estado").json()["conectada"] is False
    assert mundo.guardado().get("openai.modelo") is None


def test_rotas_de_acao_recusam_outra_origem_e_exigem_chave(mundo: Mundo) -> None:
    c = _cliente_rotas(mundo)
    de_fora = {"Origin": "https://site-mal-intencionado.example"}
    assert c.put("/alfred/openai/chave", json={"valor": CHAVE}, headers=de_fora).status_code == 403
    assert c.get("/alfred/openai/modelos", headers=CABECALHO).status_code == 409
    assert (
        c.put("/alfred/openai/modelo", json={"modelo": "x"}, headers=CABECALHO).status_code == 409
    )
    assert (
        c.put("/alfred/openai/chave", json={"valor": "curta"}, headers=CABECALHO).status_code == 422
    )


def test_rota_de_modelos_devolve_a_lista_sem_a_chave(mundo: Mundo) -> None:
    c = _cliente_rotas(mundo)
    c.put("/alfred/openai/chave", json={"valor": CHAVE}, headers=CABECALHO)
    mundo.resposta = lambda _: httpx.Response(200, json={"data": [{"id": "gpt-a"}]})
    corpo = c.get("/alfred/openai/modelos", headers=CABECALHO)
    assert corpo.json() == {"modelos": ["gpt-a"], "escolhido": None}
    mundo.resposta = lambda _: httpx.Response(401)
    falha = c.get("/alfred/openai/modelos", headers=CABECALHO)
    assert falha.status_code == 502 and CHAVE not in falha.text
