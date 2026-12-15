"""Testes de `alfred.logs`: log em arquivo sem segredos e a rota de download."""

import logging
from collections.abc import Iterator
from pathlib import Path
from typing import Any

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


def test_numero_de_telefone_do_whatsapp_e_ocultado() -> None:
    texto = "de 5511999998888@s.whatsapp.net e 123456789012:4@lid no grupo 1203630@g.us"

    limpo = ocultar_segredos(texto)

    assert "5511999998888" not in limpo
    assert "123456789012" not in limpo
    assert "<numero>@s.whatsapp.net" in limpo
    assert "<numero>@lid" in limpo


def _cliente_de_log(tmp_path: Path, **extra: Any) -> TestClient:
    app = FastAPI()
    registrar_rotas_log(app, pasta_dados=tmp_path, origens=frozenset({ORIGEM}), **extra)
    return TestClient(app, base_url=ORIGEM)


def test_interface_relata_erro_e_ele_vai_para_o_log_sem_segredo(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    cliente = _cliente_de_log(tmp_path)

    resposta = cliente.post(
        "/alfred/log/interface",
        json={"origem": "microfone", "mensagem": f"NotAllowedError key={CHAVE}\nlinha forjada"},
        headers={"Origin": ORIGEM},
    )

    assert resposta.status_code == 204
    assert "Interface (microfone): NotAllowedError" in caplog.text
    assert CHAVE not in caplog.text
    assert "\nlinha forjada" not in caplog.text


def test_interface_nao_registra_com_origem_estranha_nem_texto_gigante(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    cliente = _cliente_de_log(tmp_path)

    estranho = cliente.post(
        "/alfred/log/interface",
        json={"origem": "x", "mensagem": "y"},
        headers={"Origin": "http://site-malicioso.example"},
    )
    gigante = cliente.post("/alfred/log/interface", json={"origem": "x", "mensagem": "a" * 5000})

    assert estranho.status_code == 403
    assert gigante.status_code == 422
    assert "Interface (" not in caplog.text


def test_interface_tem_limite_de_eventos_por_minuto(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    cliente = _cliente_de_log(tmp_path, relogio=lambda: 0.0)

    for i in range(100):
        cliente.post("/alfred/log/interface", json={"origem": "chat", "mensagem": f"erro {i}"})

    assert caplog.text.count("Interface (chat)") == 30


def test_ruido_do_sdk_do_google_fica_fora_do_log(tmp_path: Path, raiz_limpa: None) -> None:
    configurar_logs(tmp_path)

    logging.getLogger("google_genai.models").info("AFC is enabled with max remote calls: 10.")
    logging.getLogger("google_genai.types").warning("non-text parts in the response")
    logging.getLogger("google_genai.models").warning("aviso que importa")
    for handler in logging.getLogger().handlers:
        handler.flush()

    texto = ler_final_do_log(tmp_path)
    assert "AFC is enabled" not in texto
    assert "non-text parts" not in texto
    assert "aviso que importa" in texto
