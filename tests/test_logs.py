"""Testes de `alfred.logs`: log em arquivo sem segredos e a rota de download."""

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from alfred.logs import (
    caminho_do_log,
    configurar_logs,
    ler_final_do_log,
    montar_relatorio,
    ocultar_segredos,
    registrar_rotas_log,
)

ORIGEM = "http://127.0.0.1:8765"
CHAVE = "AIzaSyD-chave-de-teste-1234567890abcd"


@pytest.fixture
def raiz_limpa() -> Iterator[None]:
    raiz = logging.getLogger()
    antes = list(raiz.handlers)
    nivel = raiz.level
    yield
    for handler in list(raiz.handlers):
        if handler not in antes:
            raiz.removeHandler(handler)
            handler.close()
    raiz.setLevel(nivel)


def test_oculta_chaves_tokens_e_nome_do_usuario() -> None:
    texto = (
        f"falhou com key={CHAVE} e Authorization: Bearer abcdef1234567890 "
        "em C:\\Users\\Maria\\AppData\\Roaming\\Alfred e /home/joao/dados"
    )

    limpo = ocultar_segredos(texto)

    assert CHAVE not in limpo
    assert "abcdef1234567890" not in limpo
    assert "Maria" not in limpo and "joao" not in limpo
    assert "<usuario>" in limpo and "AppData" in limpo


def test_log_grava_no_arquivo_sem_vazar_a_chave(tmp_path: Path, raiz_limpa: None) -> None:
    configurar_logs(tmp_path)

    logging.getLogger("alfred.teste").warning("O motor falhou: key=%s", CHAVE)

    conteudo = caminho_do_log(tmp_path).read_text(encoding="utf-8")
    assert "O motor falhou" in conteudo
    assert CHAVE not in conteudo


def test_configurar_logs_duas_vezes_nao_duplica_o_handler(tmp_path: Path, raiz_limpa: None) -> None:
    primeiro = configurar_logs(tmp_path)
    segundo = configurar_logs(tmp_path)

    assert primeiro is segundo
    logging.getLogger("alfred.teste").warning("uma vez")
    assert caminho_do_log(tmp_path).read_text(encoding="utf-8").count("uma vez") == 1


def test_ler_final_do_log_devolve_so_as_ultimas_linhas(tmp_path: Path) -> None:
    arquivo = caminho_do_log(tmp_path)
    arquivo.parent.mkdir(parents=True)
    arquivo.write_text("\n".join(f"linha {n}" for n in range(100)) + "\n", encoding="utf-8")

    final = ler_final_do_log(tmp_path, linhas=3)

    assert final == "linha 97\nlinha 98\nlinha 99\n"


def test_relatorio_tem_cabecalho_e_aviso_quando_o_log_esta_vazio(tmp_path: Path) -> None:
    relatorio = montar_relatorio(tmp_path)

    assert relatorio.startswith("Alfred ")
    assert "ocultados" in relatorio
    assert "(o log ainda está vazio)" in relatorio


def test_rota_devolve_o_log_como_download_e_recusa_origem_estranha(tmp_path: Path) -> None:
    arquivo = caminho_do_log(tmp_path)
    arquivo.parent.mkdir(parents=True)
    arquivo.write_text(f"erro com {CHAVE}\n", encoding="utf-8")
    app = FastAPI()
    registrar_rotas_log(app, pasta_dados=tmp_path, origens=frozenset({ORIGEM}))
    cliente = TestClient(app, base_url=ORIGEM)

    ok = cliente.get("/alfred/log", headers={"Origin": ORIGEM})
    recusada = cliente.get("/alfred/log", headers={"Origin": "http://site-estranho.example"})

    assert ok.status_code == 200
    assert "attachment" in ok.headers["content-disposition"]
    assert "erro com" in ok.text and CHAVE not in ok.text
    assert recusada.status_code == 403
