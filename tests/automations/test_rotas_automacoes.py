"""CA-12: rotas /alfred/automacoes — listar, criar, editar, ligar, apagar; origem conferida."""

import sqlite3
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from alfred.automations.rotas import registrar_rotas_automacoes
from alfred.storage import db, migrate

FUSO = timezone(timedelta(hours=-3))
AGORA = datetime(2026, 12, 14, 8, 0, tzinfo=FUSO)
ORIGEM = "http://127.0.0.1:8765"
FUNCOES = {"briefing_diario": lambda: "ok", "outra": lambda: "x"}


@pytest.fixture
def cliente(tmp_path: Path) -> Iterator[TestClient]:
    caminho = tmp_path / "rotas.sqlite"

    def abrir_banco() -> sqlite3.Connection:
        conexao = db.abrir(caminho)
        migrate.migrar(conexao)
        return conexao

    app = FastAPI()
    registrar_rotas_automacoes(
        app,
        abrir_banco=abrir_banco,
        funcoes=FUNCOES,
        origens=frozenset({ORIGEM}),
        relogio=lambda: AGORA,
    )
    yield TestClient(app)


CABECALHO = {"Origin": ORIGEM}


def _criar(cliente: TestClient, **extra: Any) -> dict[str, Any]:
    corpo = {"nome": "Resumo", "funcao": "briefing_diario", "horario": "07:30", "dias": "todos"}
    corpo.update(extra)
    resposta = cliente.post("/alfred/automacoes", json=corpo, headers=CABECALHO)
    assert resposta.status_code == 201
    dados: dict[str, Any] = resposta.json()
    return dados


def test_lista_automacoes_e_funcoes_disponiveis(cliente: TestClient) -> None:
    _criar(cliente)

    dados = cliente.get("/alfred/automacoes", headers=CABECALHO).json()

    assert [a["nome"] for a in dados["automacoes"]] == ["Resumo"]
    assert dados["funcoes"] == ["briefing_diario", "outra"]


def test_criar_nasce_desligada(cliente: TestClient) -> None:
    criada = _criar(cliente)

    assert criada["ativa"] is False


def test_criar_com_funcao_desconhecida_volta_422_em_portugues(cliente: TestClient) -> None:
    resposta = cliente.post(
        "/alfred/automacoes",
        json={"nome": "X", "funcao": "apagar_tudo", "horario": "07:30", "dias": "todos"},
        headers=CABECALHO,
    )

    assert resposta.status_code == 422
    assert "Função desconhecida" in resposta.json()["detail"]


def test_editar_muda_horario_e_nome(cliente: TestClient) -> None:
    criada = _criar(cliente)

    resposta = cliente.patch(
        f"/alfred/automacoes/{criada['id']}",
        json={"nome": "Novo nome", "horario": "09:15"},
        headers=CABECALHO,
    )

    assert resposta.status_code == 200
    assert resposta.json()["nome"] == "Novo nome"
    assert resposta.json()["horario"] == "09:15"


def test_ligar_e_desligar(cliente: TestClient) -> None:
    criada = _criar(cliente)

    ligada = cliente.patch(
        f"/alfred/automacoes/{criada['id']}/ativa", json={"ativa": True}, headers=CABECALHO
    )
    desligada = cliente.patch(
        f"/alfred/automacoes/{criada['id']}/ativa", json={"ativa": False}, headers=CABECALHO
    )

    assert ligada.json()["ativa"] is True
    assert desligada.json()["ativa"] is False


def test_apagar_e_depois_nao_encontrar(cliente: TestClient) -> None:
    criada = _criar(cliente)

    apagada = cliente.delete(f"/alfred/automacoes/{criada['id']}", headers=CABECALHO)
    depois = cliente.patch(
        f"/alfred/automacoes/{criada['id']}", json={"nome": "x"}, headers=CABECALHO
    )

    assert apagada.status_code == 200
    assert depois.status_code == 404


def test_automacao_inexistente_volta_404(cliente: TestClient) -> None:
    resposta = cliente.patch(
        "/alfred/automacoes/nao-existe/ativa", json={"ativa": True}, headers=CABECALHO
    )

    assert resposta.status_code == 404


@pytest.mark.parametrize(
    ("metodo", "caminho", "corpo"),
    [
        ("get", "/alfred/automacoes", None),
        (
            "post",
            "/alfred/automacoes",
            {"nome": "X", "funcao": "outra", "horario": "07:30", "dias": "todos"},
        ),
        ("patch", "/alfred/automacoes/x/ativa", {"ativa": True}),
        ("delete", "/alfred/automacoes/x", None),
    ],
)
def test_origem_estranha_e_recusada(
    cliente: TestClient, metodo: str, caminho: str, corpo: dict[str, Any] | None
) -> None:
    kwargs: dict[str, Any] = {"headers": {"Origin": "https://site-estranho.example"}}
    if corpo is not None:
        kwargs["json"] = corpo

    resposta = getattr(cliente, metodo)(caminho, **kwargs)

    assert resposta.status_code == 403
