"""Fila offline ligada ao app (F7-T06, CA-13).

Leitura sem rede enfileira; com a rede de volta, roda e gera aviso.

Motor, portão e navegador são falsos: nenhum teste abre página real nem fala com Outlook ou Teams.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from openjarvis.core.types import Message
from openjarvis.engine._stubs import InferenceEngine

from alfred.app import ciclo_da_fila, criar_executor_da_fila
from alfred.browser.errors import ErroNavegador
from alfred.chat import MENSAGEM_FILA, TurnoChat, conversar, registrar_rotas_chat
from alfred.engines.offline_queue import (
    ESTADO_CONCLUIDO,
    ESTADO_PENDENTE,
    Avisos,
    FilaOffline,
)
from alfred.storage import db
from alfred.storage.migrate import migrar
from alfred.tools.confirm import PortaoConfirmacao
from alfred.tools.registry import Ferramenta, TipoFerramenta
from alfred.tools.resumos import NOME_EMAILS

ORIGEM_PROPRIA = "http://127.0.0.1:8765"
TURNO = [TurnoChat("user", "Quais e-mails chegaram?")]
TEXTO_RESULTADO = "3 e-mails não lidos: um da equipe, dois de clientes."


class MotorRoteiro(InferenceEngine):  # type: ignore[misc]
    """Motor falso: devolve respostas prontas, na ordem."""

    engine_id = "roteiro"

    def __init__(self, respostas: Sequence[dict[str, Any]]) -> None:
        self._respostas = list(respostas)
        self.mensagens_recebidas: list[list[Message]] = []

    def generate(self, messages: Sequence[Message], *, model: str, **kwargs: Any) -> dict[str, Any]:
        self.mensagens_recebidas.append(list(messages))
        resposta = self._respostas.pop(0) if self._respostas else {"content": "fim"}
        return {**resposta, "motor": "roteiro"}

    async def stream(self, messages: Sequence[Message], *, model: str, **kwargs: Any) -> Any:
        yield self.generate(messages, model=model, **kwargs)["content"]

    def list_models(self) -> list[str]:
        return ["modelo"]

    def health(self) -> bool:
        return True


def _pedido_de_emails(argumentos: Mapping[str, Any] | None = None) -> dict[str, Any]:
    return {
        "content": "",
        "tool_calls": [
            {"id": "c1", "name": NOME_EMAILS, "arguments": json.dumps(argumentos or {})},
        ],
    }


def _leitura_que_depende_do_navegador(
    *,
    erro: Exception | None = None,
) -> Ferramenta:
    def executar(_argumentos: Mapping[str, Any]) -> str:
        if erro is not None:
            raise erro
        return TEXTO_RESULTADO

    return Ferramenta(
        nome=NOME_EMAILS,
        tipo=TipoFerramenta.LEITURA,
        descricao="Resume os e-mails não lidos.",
        executor=executar,
        descrever=lambda _a: "Ler e-mails.",
    )


@pytest.fixture
def conexao(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    conexao = db.abrir(tmp_path / "fila_app.sqlite")
    migrar(conexao)
    yield conexao
    conexao.close()


def test_leitura_sem_rede_vira_pedido_na_fila(conexao: sqlite3.Connection) -> None:
    fila = FilaOffline(conexao)
    portao = PortaoConfirmacao(
        {NOME_EMAILS: _leitura_que_depende_do_navegador(erro=ErroNavegador("sem rede"))}
    )
    motor = MotorRoteiro(
        [_pedido_de_emails({"pasta": "Caixa de Entrada"}), {"content": "Anotado."}]
    )

    resposta = conversar(
        TURNO, motor=motor, modelo="m", portao=portao, fila=fila, rede=lambda: False
    )

    pendentes = fila.pendentes()
    assert [(p.tipo, p.carga) for p in pendentes] == [(NOME_EMAILS, {"pasta": "Caixa de Entrada"})]
    assert fila.estado_de(pendentes[0].id) == ESTADO_PENDENTE
    ultima_ferramenta = motor.mensagens_recebidas[1][-1]
    assert ultima_ferramenta.content == MENSAGEM_FILA
    assert resposta.texto == "Anotado."


def test_erro_que_nao_e_de_rede_nao_vai_para_a_fila(conexao: sqlite3.Connection) -> None:
    fila = FilaOffline(conexao)
    portao = PortaoConfirmacao(
        {NOME_EMAILS: _leitura_que_depende_do_navegador(erro=RuntimeError("bug"))}
    )
    motor = MotorRoteiro([_pedido_de_emails(), {"content": "ok"}])

    conversar(TURNO, motor=motor, modelo="m", portao=portao, fila=fila, rede=lambda: False)

    assert fila.pendentes() == []


def test_erro_de_navegador_com_rede_no_ar_nao_vai_para_a_fila(conexao: sqlite3.Connection) -> None:
    fila = FilaOffline(conexao)
    portao = PortaoConfirmacao(
        {NOME_EMAILS: _leitura_que_depende_do_navegador(erro=ErroNavegador("login"))}
    )
    motor = MotorRoteiro([_pedido_de_emails(), {"content": "ok"}])

    conversar(TURNO, motor=motor, modelo="m", portao=portao, fila=fila, rede=lambda: True)

    assert fila.pendentes() == []


def test_ciclo_roda_o_pedido_quando_a_rede_volta_e_gera_aviso(conexao: sqlite3.Connection) -> None:
    fila = FilaOffline(conexao)
    pedido = fila.enfileirar(NOME_EMAILS, {"pasta": "Caixa de Entrada"})
    portao = PortaoConfirmacao({NOME_EMAILS: _leitura_que_depende_do_navegador()})
    avisos = Avisos()

    resumo = ciclo_da_fila(fila, criar_executor_da_fila(portao), avisos, rede=lambda: True)

    assert resumo is not None
    assert resumo.concluidos == 1
    assert fila.estado_de(pedido) == ESTADO_CONCLUIDO
    entregues = avisos.drenar()
    assert len(entregues) == 1
    assert TEXTO_RESULTADO in entregues[0]


def test_ciclo_sem_rede_nao_roda_nem_avisa(conexao: sqlite3.Connection) -> None:
    fila = FilaOffline(conexao)
    pedido = fila.enfileirar(NOME_EMAILS, {})
    chamadas: list[str] = []
    portao = PortaoConfirmacao({NOME_EMAILS: _leitura_que_depende_do_navegador()})
    avisos = Avisos()

    def executor(tipo: str, carga: dict[str, Any]) -> str | None:
        chamadas.append(tipo)
        return None

    resumo = ciclo_da_fila(fila, executor, avisos, rede=lambda: False)

    assert resumo is not None and resumo.concluidos == 0
    assert chamadas == []
    assert fila.estado_de(pedido) == ESTADO_PENDENTE
    assert avisos.drenar() == []
    assert portao.ferramentas


def test_ciclo_sem_pedidos_nao_consulta_a_rede(conexao: sqlite3.Connection) -> None:
    def rede_nao_deve_ser_consultada() -> bool:
        raise AssertionError("a sonda não deve rodar sem pedidos")

    assert (
        ciclo_da_fila(
            FilaOffline(conexao), lambda t, c: None, Avisos(), rede=rede_nao_deve_ser_consultada
        )
        is None
    )


def test_executor_recusa_ferramenta_que_nao_e_de_leitura_de_rede() -> None:
    portao = PortaoConfirmacao({NOME_EMAILS: _leitura_que_depende_do_navegador()})
    executor = criar_executor_da_fila(portao)

    with pytest.raises(ValueError, match="fora da lista da fila"):
        executor("responder_email", {"id": "1", "texto": "oi"})


def test_rota_de_avisos_entrega_cada_aviso_uma_vez(conexao: sqlite3.Connection) -> None:
    avisos = Avisos()
    avisos.adicionar(["Pedido feito offline, agora com a conexão:\n" + TEXTO_RESULTADO])
    app = FastAPI()
    registrar_rotas_chat(
        app,
        motor=MotorRoteiro([]),
        modelo="m",
        portao=PortaoConfirmacao({}),
        origens=frozenset({ORIGEM_PROPRIA}),
        fila=FilaOffline(conexao),
        avisos=avisos,
    )
    cliente = TestClient(app)

    primeira = cliente.get("/alfred/avisos")
    segunda = cliente.get("/alfred/avisos")

    assert primeira.status_code == 200
    assert primeira.json()["avisos"] == [
        "Pedido feito offline, agora com a conexão:\n" + TEXTO_RESULTADO
    ]
    assert segunda.json() == {"avisos": []}


def test_rota_de_avisos_recusa_outra_origem(conexao: sqlite3.Connection) -> None:
    app = FastAPI()
    registrar_rotas_chat(
        app,
        motor=MotorRoteiro([]),
        modelo="m",
        portao=PortaoConfirmacao({}),
        origens=frozenset({ORIGEM_PROPRIA}),
        avisos=Avisos(),
    )

    resposta = TestClient(app).get("/alfred/avisos", headers={"Origin": "http://site.exemplo"})

    assert resposta.status_code == 403
