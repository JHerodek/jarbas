from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from alfred.programas import (
    ErroProgramas,
    Programa,
    descobrir_instalados,
    juntar_programas,
    ler_programas,
    registrar_rotas_programas,
    validar_lista,
    validar_programa,
)
from alfred.servicos import Servicos
from alfred.storage.db import abrir, caminho_banco
from alfred.storage.migrate import migrar

ORIGEM = "http://127.0.0.1:8765"
CABECALHO = {"Origin": ORIGEM}


def _cliente(pasta: Path) -> TestClient:
    conexao = abrir(caminho_banco(pasta))
    migrar(conexao)
    conexao.close()
    app = FastAPI()
    registrar_rotas_programas(app, servicos=Servicos(pasta), origens=frozenset({ORIGEM}))
    return TestClient(app)


def test_descobre_atalhos_do_menu_iniciar_e_ignora_desinstaladores(tmp_path: Path) -> None:
    (tmp_path / "Office").mkdir()
    (tmp_path / "Office" / "Excel.lnk").write_text("x")
    (tmp_path / "Bloco de Notas.lnk").write_text("x")
    (tmp_path / "Desinstalar App.lnk").write_text("x")
    (tmp_path / "Leia-me.txt").write_text("x")
    nomes = [p.nome for p in descobrir_instalados([tmp_path, tmp_path / "nao-existe"])]
    assert nomes == ["Bloco de Notas", "Excel"]


def test_cadastrado_vence_instalado_de_mesmo_nome() -> None:
    cad = [Programa("Excel", r"C:\meu\excel.exe")]
    inst = [Programa("excel", r"C:\menu\Excel.lnk"), Programa("Word", r"C:\menu\Word.lnk")]
    assert juntar_programas(cad, inst) == [cad[0], inst[1]]


@pytest.mark.parametrize(
    "nome,caminho",
    [
        ("", r"C:\a.exe"),
        ("A", "a.exe"),
        ("A", r"C:\a.bat"),
        ("A", r"C:\a|b.exe"),
    ],
)
def test_validacoes_recusam(nome: str, caminho: str) -> None:
    with pytest.raises(ErroProgramas):
        validar_programa(nome, caminho)


def test_lista_repetida_e_recusada() -> None:
    item = {"nome": "A", "caminho": r"C:\a.exe"}
    with pytest.raises(ErroProgramas):
        validar_lista([item, {"nome": "a", "caminho": r"C:\b.exe"}])


def test_valor_estragado_vira_lista_vazia() -> None:
    assert ler_programas({"programas": "{não é json"}) == []
    assert ler_programas({}) == []


def test_rotas_gravam_e_leem(tmp_path: Path) -> None:
    c = _cliente(tmp_path)
    dados = {"programas": [{"nome": "App", "caminho": r"C:\App\app.exe"}]}
    assert c.put("/alfred/programas", json=dados, headers=CABECALHO).status_code == 200
    lido = c.get("/alfred/programas", headers=CABECALHO).json()
    assert lido["programas"] == dados["programas"]


def test_rota_recusa_dado_invalido_e_origem_estranha(tmp_path: Path) -> None:
    c = _cliente(tmp_path)
    ruim = {"programas": [{"nome": "App", "caminho": "app.exe"}]}
    resposta = c.put("/alfred/programas", json=ruim, headers=CABECALHO)
    assert resposta.status_code == 422
    assert c.get("/alfred/programas", headers={"Origin": "http://evil.example"}).status_code >= 400
