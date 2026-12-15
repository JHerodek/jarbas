"""Testes do diagnóstico (FU-T22): rede e navegador falsos, nenhuma chamada real."""

from __future__ import annotations

from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from alfred.configuracoes import ErroConfiguracao
from alfred.diagnostico import (
    registrar_rotas_diagnostico,
    rodar_diagnostico,
    verificar_chave,
    verificar_chromium,
    verificar_foundry,
    verificar_internet,
    verificar_whatsapp,
)

ORIGEM = "http://127.0.0.1:8765"
CHAVE = "AIzaChaveDeTeste-1234567890"


def _http(status: int | None) -> httpx.Client:
    def tratar(requisicao: httpx.Request) -> httpx.Response:
        if status is None:
            raise httpx.ConnectError("sem rede", request=requisicao)
        return httpx.Response(status, json={})

    return httpx.Client(transport=httpx.MockTransport(tratar))


def _tcp_falha() -> None:
    raise OSError("bloqueado")


def _tcp_ok() -> None:
    return None


def test_internet_ok_quando_direto_e_https_funcionam() -> None:
    v = verificar_internet(_http(403), tcp=_tcp_ok, ambiente={})

    assert v.ok is True
    assert "Conexão direta: ok" in v.detalhe
    assert "HTTPS: ok (resposta 403)" in v.detalhe
    assert "Proxy no ambiente: não" in v.detalhe


def test_internet_mostra_quando_so_a_conexao_direta_falha() -> None:
    v = verificar_internet(_http(403), tcp=_tcp_falha, ambiente={"HTTPS_PROXY": "http://x:1"})

    assert v.ok is True
    assert "Conexão direta: falhou (OSError)" in v.detalhe
    assert "Proxy no ambiente: sim" in v.detalhe
    assert "http://x" not in v.detalhe


def test_internet_falha_sem_nenhuma_conexao() -> None:
    v = verificar_internet(_http(None), tcp=_tcp_falha, ambiente={})

    assert v.ok is False
    assert "HTTPS: falhou (ConnectError)" in v.detalhe
    assert "VPN" in v.detalhe


def test_chave_ausente_aceita_recusada_e_nao_testada() -> None:
    assert verificar_chave(None, lambda _c: True).ok is False
    assert verificar_chave(CHAVE, lambda _c: True).ok is True
    assert verificar_chave(CHAVE, lambda _c: False).ok is None

    def recusa(_chave: str) -> bool:
        raise ErroConfiguracao("O Google recusou essa chave.")

    recusada = verificar_chave(CHAVE, recusa)
    assert recusada.ok is False
    assert "recusou" in recusada.detalhe
    assert CHAVE not in recusada.detalhe


def test_foundry_ausente_e_opcional() -> None:
    assert verificar_foundry(None).ok is None
    assert verificar_foundry(object()).ok is True


def test_chromium_presente_ausente_e_falha_ao_iniciar(tmp_path: Path) -> None:
    existente = tmp_path / "chrome.exe"
    existente.write_text("x")

    assert verificar_chromium(lambda: str(existente)).ok is True
    ausente = verificar_chromium(lambda: str(tmp_path / "nao-existe.exe"))
    assert ausente.ok is False
    assert "não encontrado" in ausente.detalhe

    def quebra() -> str:
        raise RuntimeError("detalhe interno")

    falha = verificar_chromium(quebra)
    assert falha.ok is False
    assert "RuntimeError" in falha.detalhe
    assert "detalhe interno" not in falha.detalhe


def test_whatsapp_desligado_ligado_e_com_erro() -> None:
    assert verificar_whatsapp(False, None).ok is None
    assert verificar_whatsapp(True, None).ok is True
    erro = verificar_whatsapp(True, "Não foi possível conectar ao WhatsApp.")
    assert erro.ok is False
    assert "conectar" in erro.detalhe


class ServicosFalsos:
    def __init__(self, guardadas: dict[str, str] | None = None) -> None:
        self._guardadas = guardadas or {}

    def configuracoes_guardadas(self) -> dict[str, str]:
        return self._guardadas

    def integracao_ligada(self, nome: str) -> bool:
        return False

    def erro_whatsapp(self) -> str | None:
        return None


def test_rota_devolve_todas_as_verificacoes_sem_expor_a_chave(tmp_path: Path) -> None:
    chrome = tmp_path / "chrome.exe"
    chrome.write_text("x")
    app = FastAPI()
    registrar_rotas_diagnostico(
        app,
        servicos=ServicosFalsos({"GEMINI_API_KEY": CHAVE}),
        origens=frozenset({ORIGEM}),
        ambiente={},
        cliente=_http(403),
        tcp=_tcp_ok,
        testar=lambda _c: True,
        chromium=lambda: str(chrome),
        motor_local=lambda: None,
    )
    cliente = TestClient(app, base_url=ORIGEM)

    resposta = cliente.get("/alfred/diagnostico", headers={"Origin": ORIGEM})

    assert resposta.status_code == 200
    ids = [v["id"] for v in resposta.json()["verificacoes"]]
    assert ids == ["internet", "chave", "foundry", "chromium", "whatsapp"]
    assert CHAVE not in resposta.text


def test_rota_recusa_origem_estranha() -> None:
    app = FastAPI()
    registrar_rotas_diagnostico(
        app,
        servicos=ServicosFalsos(),
        origens=frozenset({ORIGEM}),
        ambiente={},
        cliente=_http(403),
        tcp=_tcp_ok,
        testar=lambda _c: True,
        chromium=lambda: "x",
        motor_local=lambda: None,
    )

    resposta = TestClient(app, base_url=ORIGEM).get(
        "/alfred/diagnostico", headers={"Origin": "http://site-estranho.example"}
    )

    assert resposta.status_code == 403


def test_rodar_diagnostico_usa_a_chave_do_ambiente_antes_da_guardada() -> None:
    vistas: list[str] = []

    def testar(chave: str) -> bool:
        vistas.append(chave)
        return True

    rodar_diagnostico(
        ServicosFalsos({"GEMINI_API_KEY": "guardada-0000000000000"}),
        ambiente={"GEMINI_API_KEY": "ambiente-0000000000000"},
        cliente=_http(403),
        tcp=_tcp_ok,
        testar=testar,
        chromium=lambda: "x",
        motor_local=lambda: None,
    )

    assert vistas == ["ambiente-0000000000000"]
