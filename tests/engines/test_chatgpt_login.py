"""Gerente do login com o ChatGPT (FU-T17): callback real em loopback, credenciais e rotas."""

from __future__ import annotations

import sqlite3
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import chatgpt_falso as falso
import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from alfred.chatgpt_login import CHAVE_CREDENCIAIS, GerenteChatGPT, registrar_rotas_chatgpt
from alfred.engines import chatgpt_auth as auth
from alfred.storage.db import abrir, caminho_banco, ler_settings
from alfred.storage.migrate import migrar

ORIGEM = "http://127.0.0.1:8765"
CABECALHO = {"Origin": ORIGEM}


def _local(url: str, parametros: dict[str, str] | None = None) -> httpx.Response:
    """GET no loopback sem passar por proxy do ambiente (trust_env=False)."""
    with httpx.Client(trust_env=False, timeout=5) as cliente:
        return cliente.get(url, params=parametros)


class Mundo:
    """Banco de teste, servidor da OpenAI falso e um 'navegador' que só guarda a URL aberta."""

    def __init__(self, pasta: Path) -> None:
        self.pasta = pasta
        conexao = abrir(caminho_banco(pasta))
        migrar(conexao)
        conexao.close()
        self.urls: list[str] = []
        self.nonce = ""
        self.agora = falso.AGORA
        self.resposta_refresh: Callable[[], httpx.Response] = lambda: httpx.Response(
            200,
            json={
                "access_token": "novo-access",
                "refresh_token": "novo-refresh",
                "expires_in": 3600,
                "scope": f"openid {auth.ESCOPO_PLANO}",
            },
        )
        self.gerente = GerenteChatGPT(
            self.abrir,
            cliente=httpx.Client(transport=httpx.MockTransport(self._openai)),
            abrir_navegador=self.urls.append,
            relogio=lambda: self.agora,
            portas=(0,),
        )

    def abrir(self) -> sqlite3.Connection:
        return abrir(caminho_banco(self.pasta))

    def _openai(self, pedido: httpx.Request) -> httpx.Response:
        if pedido.url.path.endswith("jwks.json"):
            return httpx.Response(200, json=falso.jwks())
        formulario = {k: v[0] for k, v in parse_qs(pedido.content.decode()).items()}
        if formulario["grant_type"] == "refresh_token":
            return self.resposta_refresh()
        return httpx.Response(200, json=falso.resposta_de_token(self.nonce))

    def entrar(self) -> dict[str, str]:
        self.gerente.iniciar_login()
        consulta = {k: v[0] for k, v in parse_qs(urlsplit(self.urls[-1]).query).items()}
        # O nonce está na URL; o servidor falso o devolve dentro do ID token.
        self.nonce = consulta["nonce"]
        return consulta

    def callback(self, consulta: dict[str, str], **extra: str) -> httpx.Response:
        porta = urlsplit(consulta["redirect_uri"]).port
        parametros = {"code": "cod", "state": consulta["state"], "client_id": falso.CLIENT_ID}
        parametros.update(extra)
        return _local(f"http://127.0.0.1:{porta}/auth/callback", parametros)

    def esperar(self, estado: str) -> None:
        for _ in range(100):
            if self.gerente.estado()["estado"] == estado:
                return
            time.sleep(0.05)
        raise AssertionError(f"estado final era {self.gerente.estado()['estado']}")


@pytest.fixture
def mundo(tmp_path: Path) -> Any:
    m = Mundo(tmp_path)
    yield m
    m.gerente.sair()


def test_login_completo_guarda_credenciais_e_mostra_so_o_e_mail(mundo: Mundo) -> None:
    consulta = mundo.entrar()
    assert mundo.gerente.estado()["estado"] == "aguardando"
    resposta = mundo.callback(consulta)
    assert resposta.status_code == 200 and "Pode fechar" in resposta.text
    mundo.esperar("conectado")
    estado = mundo.gerente.estado()
    assert estado["conectado"] is True and estado["email"] == "pessoa@exemplo.com"
    conexao = mundo.abrir()
    try:
        guardado = ler_settings(conexao)[CHAVE_CREDENCIAIS]
    finally:
        conexao.close()
    assert falso.ACCESS in guardado  # fica só no SQLite local...
    assert all(segredo not in str(estado) for segredo in falso.SEGREDOS)  # ...e nunca na tela


def test_callback_com_state_errado_nao_guarda_nada(mundo: Mundo) -> None:
    consulta = mundo.entrar()
    mundo.callback(consulta, state="adulterado")
    assert mundo.gerente.credenciais() is None


def test_pedido_forjado_nao_gasta_a_tentativa_do_login_em_andamento(mundo: Mundo) -> None:
    """Uma página qualquer batendo no callback com state errado não derruba o login real."""
    consulta = mundo.entrar()
    mundo.callback(consulta, state="adulterado")
    assert mundo.gerente.estado()["estado"] == "aguardando"
    mundo.callback(consulta)  # o callback legítimo, depois do forjado, ainda funciona
    mundo.esperar("conectado")
    assert mundo.gerente.credenciais() is not None


def test_o_codigo_so_vale_uma_vez(mundo: Mundo) -> None:
    consulta = mundo.entrar()
    primeira = mundo.callback(consulta)
    assert "Pode fechar" in primeira.text
    mundo.esperar("conectado")
    # O servidor local fecha logo após o primeiro uso; um segundo pedido não é atendido.
    with pytest.raises(httpx.HTTPError):
        for _ in range(20):
            mundo.callback(consulta)
            time.sleep(0.05)


def test_so_o_caminho_do_callback_responde(mundo: Mundo) -> None:
    consulta = mundo.entrar()
    porta = urlsplit(consulta["redirect_uri"]).port
    assert _local(f"http://127.0.0.1:{porta}/outro").status_code == 404


def test_token_valido_nao_renova(mundo: Mundo) -> None:
    mundo.callback(mundo.entrar())
    mundo.esperar("conectado")
    assert mundo.gerente.token() == falso.ACCESS


def test_token_vencido_renova_e_troca_tudo_junto(mundo: Mundo) -> None:
    mundo.callback(mundo.entrar())
    mundo.esperar("conectado")
    mundo.agora = falso.AGORA + 7200
    assert mundo.gerente.token() == "novo-access"
    novas = mundo.gerente.credenciais()
    assert novas is not None
    assert (novas.access_token, novas.refresh_token) == ("novo-access", "novo-refresh")
    assert novas.expira_em == mundo.agora + 3600


def test_refresh_inutilizavel_apaga_o_login(mundo: Mundo) -> None:
    mundo.callback(mundo.entrar())
    mundo.esperar("conectado")
    mundo.agora = falso.AGORA + 7200
    mundo.resposta_refresh = lambda: httpx.Response(400, json={"error": "refresh_token_reused"})
    with pytest.raises(auth.SessaoExpirada):
        mundo.gerente.token()
    assert mundo.gerente.credenciais() is None


def test_falha_de_rede_na_renovacao_mantem_o_login(mundo: Mundo) -> None:
    mundo.callback(mundo.entrar())
    mundo.esperar("conectado")
    mundo.agora = falso.AGORA + 7200
    mundo.resposta_refresh = lambda: httpx.Response(503, json={})
    with pytest.raises(auth.RedeIndisponivel):
        mundo.gerente.token()
    assert mundo.gerente.credenciais() is not None


def test_renovacao_lenta_nao_trava_a_leitura_do_estado(mundo: Mundo) -> None:
    mundo.callback(mundo.entrar())
    mundo.esperar("conectado")
    mundo.agora = falso.AGORA + 7200
    na_rede = threading.Event()
    liberar = threading.Event()

    def lenta() -> httpx.Response:
        na_rede.set()
        liberar.wait(timeout=10)
        return httpx.Response(503, json={})

    mundo.resposta_refresh = lenta
    fio = threading.Thread(target=lambda: _ignorar(mundo.gerente.token), daemon=True)
    fio.start()
    try:
        assert na_rede.wait(timeout=5)
        resultado: list[dict[str, Any]] = []
        leitor = threading.Thread(target=lambda: resultado.append(mundo.gerente.estado()))
        leitor.start()
        leitor.join(timeout=2)
        assert not leitor.is_alive(), "estado() ficou preso esperando a rede da renovação"
        assert resultado[0]["conectado"] is True
    finally:
        liberar.set()
        fio.join(timeout=5)


def _ignorar(acao: Callable[[], object]) -> None:
    try:
        acao()
    except auth.ErroLoginChatGPT:
        pass


def test_sair_apaga_credenciais_e_modelo(mundo: Mundo) -> None:
    mundo.callback(mundo.entrar())
    mundo.esperar("conectado")
    mundo.gerente.definir_modelo("gpt-x")
    mundo.gerente.sair()
    assert mundo.gerente.credenciais() is None and mundo.gerente.modelo() is None
    assert mundo.gerente.estado()["conectado"] is False


def test_sem_login_o_token_pede_para_entrar(mundo: Mundo) -> None:
    with pytest.raises(auth.ErroLoginChatGPT, match="Entre com o ChatGPT"):
        mundo.gerente.token()


def test_segundo_login_reusa_client_id_e_id_do_computador(mundo: Mundo) -> None:
    primeiro = mundo.entrar()
    mundo.callback(primeiro)
    mundo.esperar("conectado")
    segundo = mundo.entrar()
    assert segundo["client_id"] == falso.CLIENT_ID
    assert "agent_name_hint" not in segundo
    assert segundo["ext_agent_host_id"] == primeiro["ext_agent_host_id"]


def _cliente_rotas(mundo: Mundo) -> TestClient:
    app = FastAPI()
    registrar_rotas_chatgpt(app, mundo.gerente, origens=frozenset({ORIGEM}))
    return TestClient(app)


def test_rotas_nunca_devolvem_token(mundo: Mundo) -> None:
    cliente = _cliente_rotas(mundo)
    consulta = cliente.post("/alfred/chatgpt/entrar", headers=CABECALHO).json()
    assert consulta["url"].startswith(auth.URL_AUTORIZAR)
    mundo.nonce = parse_qs(urlsplit(consulta["url"]).query)["nonce"][0]
    estado_url = {k: v[0] for k, v in parse_qs(urlsplit(consulta["url"]).query).items()}
    mundo.callback(estado_url)
    mundo.esperar("conectado")
    textos = [
        cliente.get("/alfred/chatgpt/estado").text,
        cliente.put("/alfred/chatgpt/modelo", json={"modelo": "gpt-x"}, headers=CABECALHO).text,
    ]
    assert all(segredo not in t for t in textos for segredo in falso.SEGREDOS)
    assert '"email":"pessoa@exemplo.com"' in textos[0].replace(" ", "")


def test_rotas_de_acao_recusam_outra_origem(mundo: Mundo) -> None:
    cliente = _cliente_rotas(mundo)
    ruim = {"Origin": "https://site-mal-intencionado.exemplo"}
    assert cliente.post("/alfred/chatgpt/entrar", headers=ruim).status_code == 403
    assert cliente.post("/alfred/chatgpt/sair", headers=ruim).status_code == 403
    assert mundo.urls == []


def test_modelo_exige_login_e_valida_o_nome(mundo: Mundo) -> None:
    cliente = _cliente_rotas(mundo)
    assert (
        cliente.put("/alfred/chatgpt/modelo", json={"modelo": "x"}, headers=CABECALHO).status_code
        == 409
    )
    assert cliente.get("/alfred/chatgpt/modelos", headers=CABECALHO).status_code == 409


def test_conexao_muda_nao_trava_o_login(mundo: Mundo) -> None:
    """Preconnect do navegador: abre o soquete e não manda nada. O callback real ainda passa."""
    import socket

    consulta = mundo.entrar()
    porta = urlsplit(consulta["redirect_uri"]).port
    with socket.create_connection(("127.0.0.1", porta), timeout=5):
        mundo.callback(consulta)
        mundo.esperar("conectado")


def test_falha_inesperada_no_callback_termina_em_erro_e_nao_fica_aguardando(
    mundo: Mundo, monkeypatch: pytest.MonkeyPatch
) -> None:
    consulta = mundo.entrar()

    def quebrar(_credenciais: object) -> None:
        raise sqlite3.OperationalError("disco cheio")

    monkeypatch.setattr(mundo.gerente, "_guardar", quebrar)
    resposta = mundo.callback(consulta)

    assert resposta.status_code == 200
    mundo.esperar("erro")
    assert "Não consegui concluir o login" in mundo.gerente.estado()["mensagem"]


def test_erro_do_novo_login_nao_e_escondido_por_credenciais_antigas(mundo: Mundo) -> None:
    mundo.callback(mundo.entrar())
    mundo.esperar("conectado")
    consulta = mundo.entrar()
    mundo.callback(consulta, error="access_denied")
    mundo.esperar("erro")

    estado = mundo.gerente.estado()
    assert estado["estado"] == "erro" and estado["conectado"] is True


def test_banco_falhando_ao_iniciar_nao_deixa_a_porta_ocupada(
    mundo: Mundo, monkeypatch: pytest.MonkeyPatch
) -> None:
    abertos: list[object] = []
    original = mundo.gerente._abrir_servidor

    def espiar() -> Any:
        servidor = original()
        abertos.append(servidor)
        return servidor

    monkeypatch.setattr(mundo.gerente, "_abrir_servidor", espiar)

    def quebrar() -> str:
        raise sqlite3.OperationalError("banco indisponível")

    monkeypatch.setattr(mundo.gerente, "_id_do_computador", quebrar)
    with pytest.raises(sqlite3.OperationalError):
        mundo.gerente.iniciar_login()

    assert abertos == []  # o banco é lido antes de abrir a porta
