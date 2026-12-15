"""CA-1 a CA-4 (FU-T18): rota `GET /alfred/ferramentas`, a lista fechada só para leitura."""

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from alfred.servicos import Servicos
from alfred.storage.db import abrir, caminho_banco, gravar_setting
from alfred.storage.migrate import migrar
from alfred.tools.catalogo import INTEGRACAO_DA_FERRAMENTA, criar_catalogo
from alfred.tools.registry import Ferramenta, TipoFerramenta
from alfred.tools.rotas import NOTA_ENVIO_EMAIL_DESLIGADO, registrar_rotas_ferramentas

ORIGEM = "http://127.0.0.1:8765"
CABECALHO = {"Origin": ORIGEM}


def _servicos(pasta: Path, ajustes: dict[str, str] | None = None) -> Servicos:
    conexao = abrir(caminho_banco(pasta))
    migrar(conexao)
    for chave, valor in (ajustes or {}).items():
        gravar_setting(conexao, chave, valor)
    conexao.close()
    return Servicos(pasta)


def _cliente(
    servicos: Servicos,
    catalogo: Callable[[Servicos], Mapping[str, Ferramenta]] = criar_catalogo,
) -> TestClient:
    app = FastAPI()
    registrar_rotas_ferramentas(
        app, servicos=servicos, origens=frozenset({ORIGEM}), catalogo=catalogo
    )
    return TestClient(app)


def _lista(cliente: TestClient) -> dict[str, dict[str, Any]]:
    resposta = cliente.get("/alfred/ferramentas", headers=CABECALHO)
    assert resposta.status_code == 200
    return {item["nome"]: item for item in resposta.json()["ferramentas"]}


def test_lista_exatamente_as_ferramentas_do_catalogo(tmp_path: Path) -> None:
    servicos = _servicos(tmp_path)

    itens = _lista(_cliente(servicos))

    assert set(itens) == set(criar_catalogo(servicos))
    assert set(itens) == set(INTEGRACAO_DA_FERRAMENTA)
    for item in itens.values():
        assert item["descricao"]
        assert set(item) == {
            "nome",
            "descricao",
            "tipo",
            "pede_confirmacao",
            "integracao",
            "integracao_ligada",
            "nota",
        }


def test_externas_pedem_confirmacao_e_leituras_nao(tmp_path: Path) -> None:
    servicos = _servicos(tmp_path)
    catalogo = criar_catalogo(servicos)

    itens = _lista(_cliente(servicos))

    for nome, ferramenta in catalogo.items():
        externa = ferramenta.tipo is TipoFerramenta.EXTERNA
        assert itens[nome]["pede_confirmacao"] is externa
        esperado = {"EXTERNA": "externa", "LOCAL": "local", "LEITURA": "leitura"}
        assert itens[nome]["tipo"] == esperado[ferramenta.tipo.name]
    assert itens["enviar_whatsapp"]["pede_confirmacao"] is True
    assert itens["resumir_emails"]["pede_confirmacao"] is False


def test_integracao_desligada_aparece_e_muda_ao_ligar(tmp_path: Path) -> None:
    servicos = _servicos(tmp_path)
    cliente = _cliente(servicos)

    assert _lista(cliente)["resumir_emails"]["integracao_ligada"] is False
    assert _lista(cliente)["abrir_claude"]["integracao"] is None
    assert _lista(cliente)["abrir_claude"]["integracao_ligada"] is True

    conexao = abrir(caminho_banco(tmp_path))
    gravar_setting(conexao, "integracao.outlook_web", "1")
    conexao.close()

    itens = _lista(cliente)
    assert itens["resumir_emails"]["integracao_ligada"] is True
    assert itens["agenda_do_dia"]["integracao_ligada"] is True
    assert itens["resumir_teams"]["integracao_ligada"] is False


def test_email_avisa_que_o_envio_esta_desligado(tmp_path: Path) -> None:
    itens = _lista(_cliente(_servicos(tmp_path)))

    assert itens["responder_email"]["nota"] == NOTA_ENVIO_EMAIL_DESLIGADO
    assert itens["resumir_emails"]["nota"] is None


def test_origem_estranha_e_recusada(tmp_path: Path) -> None:
    cliente = _cliente(_servicos(tmp_path))

    resposta = cliente.get("/alfred/ferramentas", headers={"Origin": "http://outra.pagina"})

    assert resposta.status_code == 403


def test_listar_nao_executa_nenhuma_ferramenta(tmp_path: Path) -> None:
    servicos = _servicos(tmp_path)
    chamadas: list[str] = []

    def explode(_argumentos: Mapping[str, Any]) -> str:
        chamadas.append("executou")
        raise AssertionError("a lista não pode executar ferramenta")

    def catalogo(_servicos: Servicos) -> dict[str, Ferramenta]:
        return {
            "agenda_do_dia": Ferramenta(
                nome="agenda_do_dia",
                tipo=TipoFerramenta.LEITURA,
                descricao="Falsa.",
                executor=explode,
                descrever=lambda _a: "descrição",
            )
        }

    itens = _lista(_cliente(servicos, catalogo))

    assert list(itens) == ["agenda_do_dia"]
    assert chamadas == []


@pytest.mark.parametrize("nome", sorted(INTEGRACAO_DA_FERRAMENTA))
def test_toda_ferramenta_tem_integracao_conhecida(nome: str, tmp_path: Path) -> None:
    integracao = INTEGRACAO_DA_FERRAMENTA[nome]
    if integracao is not None:
        assert _servicos(tmp_path).integracao_ligada(integracao) in (True, False)
