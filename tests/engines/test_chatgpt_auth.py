"""Login com o ChatGPT (FU-T17): PKCE, callback, troca de código, ID token e renovação."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from urllib.parse import parse_qs, urlsplit

import chatgpt_falso as falso
import httpx
import pytest

from alfred.engines import chatgpt_auth as auth


def _tentativa(client_id: str | None = None) -> auth.Tentativa:
    return auth.nova_tentativa(porta=1455, id_do_computador="urn:uuid:abc", client_id=client_id)


def _cliente(tratar: Callable[[httpx.Request], httpx.Response]) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(tratar))


def _servidor(corpo_token: dict[str, Any], status: int = 200) -> httpx.Client:
    def tratar(pedido: httpx.Request) -> httpx.Response:
        if pedido.url.path.endswith("jwks.json"):
            return httpx.Response(200, json=falso.jwks())
        return httpx.Response(status, json=corpo_token)

    return _cliente(tratar)


def test_cada_tentativa_tem_state_nonce_e_pkce_novos() -> None:
    a, b = _tentativa(), _tentativa()
    assert len({a.estado, b.estado}) == 2
    assert len({a.nonce, b.nonce}) == 2
    assert len({a.verificador, b.verificador}) == 2
    assert a.redirect_uri == "http://127.0.0.1:1455/auth/callback"


def test_url_de_autorizacao_do_primeiro_registro() -> None:
    t = _tentativa()
    partes = urlsplit(auth.url_de_autorizacao(t))
    q = {k: v[0] for k, v in parse_qs(partes.query).items()}
    assert f"{partes.scheme}://{partes.netloc}{partes.path}" == auth.URL_AUTORIZAR
    assert q["client_id"] == "dynamic_agent_client"
    assert q["agent_name_hint"] == "Alfred"
    assert q["ext_agent_host_id"] == "urn:uuid:abc"
    assert q["code_challenge_method"] == "S256"
    assert q["code_challenge"] == t.desafio
    assert q["resource"] == auth.RECURSO
    assert auth.ESCOPO_PLANO in q["scope"].split()
    assert q["state"] == t.estado and q["nonce"] == t.nonce


def test_reentrada_usa_client_id_emitido_sem_nome_do_app() -> None:
    t = _tentativa(falso.CLIENT_ID)
    q = {
        k: v[0]
        for k, v in parse_qs(
            urlsplit(auth.url_de_autorizacao(t, id_token_dica="dica")).query
        ).items()
    }
    assert q["client_id"] == falso.CLIENT_ID
    assert "agent_name_hint" not in q
    assert q["id_token_hint"] == "dica"


def test_callback_com_state_diferente_e_recusado() -> None:
    t = _tentativa()
    with pytest.raises(auth.ErroLoginChatGPT):
        auth.validar_callback({"code": "c", "state": "outro", "client_id": "oaiapp_x"}, t)


def test_callback_negado_tem_mensagem_propria() -> None:
    t = _tentativa()
    with pytest.raises(auth.ErroLoginChatGPT, match="não autorizou"):
        auth.validar_callback({"error": "access_denied", "state": t.estado}, t)


def test_registro_sem_client_id_emitido_e_incompleto() -> None:
    t = _tentativa()
    with pytest.raises(auth.ErroLoginChatGPT):
        auth.validar_callback({"code": "c", "state": t.estado}, t)
    with pytest.raises(auth.ErroLoginChatGPT):
        auth.validar_callback(
            {"code": "c", "state": t.estado, "client_id": "dynamic_agent_client"}, t
        )


def test_reentrada_recusa_client_id_trocado() -> None:
    t = _tentativa(falso.CLIENT_ID)
    with pytest.raises(auth.ErroLoginChatGPT):
        auth.validar_callback({"code": "c", "state": t.estado, "client_id": "oaiapp_outro"}, t)
    ok = auth.validar_callback({"code": "c", "state": t.estado}, t)
    assert ok.client_id == falso.CLIENT_ID


def _trocar(corpo: dict[str, Any], t: auth.Tentativa, status: int = 200) -> auth.Credenciais:
    retorno = auth.RetornoCallback("codigo", falso.CLIENT_ID)
    return auth.trocar_codigo(retorno, t, cliente=_servidor(corpo, status), agora=falso.AGORA)


def test_troca_de_codigo_guarda_tokens_e_e_mail() -> None:
    t = _tentativa()
    cred = _trocar(falso.resposta_de_token(t.nonce), t)
    assert cred.email == "pessoa@exemplo.com"
    assert cred.access_token == falso.ACCESS and cred.refresh_token == falso.REFRESH
    assert cred.client_id == falso.CLIENT_ID
    assert cred.expira_em == falso.AGORA + 3600
    assert falso.ACCESS not in repr(cred)


def test_troca_envia_pkce_resource_e_sem_segredo() -> None:
    t = _tentativa()
    vistos: list[dict[str, str]] = []

    def tratar(pedido: httpx.Request) -> httpx.Response:
        if pedido.url.path.endswith("jwks.json"):
            return httpx.Response(200, json=falso.jwks())
        vistos.append({k: v[0] for k, v in parse_qs(pedido.content.decode()).items()})
        return httpx.Response(200, json=falso.resposta_de_token(t.nonce))

    auth.trocar_codigo(
        auth.RetornoCallback("cod", falso.CLIENT_ID), t, cliente=_cliente(tratar), agora=falso.AGORA
    )
    envio = vistos[0]
    assert envio["grant_type"] == "authorization_code"
    assert envio["code_verifier"] == t.verificador
    assert envio["redirect_uri"] == t.redirect_uri
    assert envio["resource"] == auth.RECURSO
    assert "client_secret" not in envio


def test_sem_escopo_do_plano_o_login_e_recusado() -> None:
    t = _tentativa()
    corpo = falso.resposta_de_token(t.nonce, escopo="openid email offline_access")
    with pytest.raises(auth.ErroLoginChatGPT, match="não liberou o uso do plano"):
        _trocar(corpo, t)


@pytest.mark.parametrize(
    "defeito",
    [
        {"audiencia": "oaiapp_outro"},
        {"emissor": "https://falso.exemplo"},
        {"expira": falso.AGORA - 3600},
        {"algoritmo": "none"},
        {"assinar": False},
    ],
)
def test_id_token_invalido_e_recusado(defeito: dict[str, Any]) -> None:
    t = _tentativa()
    with pytest.raises(auth.ErroLoginChatGPT):
        _trocar(falso.resposta_de_token(t.nonce, **defeito), t)


def test_id_token_com_nonce_de_outra_tentativa_e_recusado() -> None:
    t = _tentativa()
    with pytest.raises(auth.ErroLoginChatGPT):
        _trocar(falso.resposta_de_token("nonce-de-outra-tentativa"), t)


def test_troca_recusada_pela_openai_nao_vaza_corpo() -> None:
    t = _tentativa()
    with pytest.raises(auth.ErroLoginChatGPT) as erro:
        _trocar({"error": "invalid_grant", "detalhe": falso.ACCESS}, t, status=400)
    assert falso.ACCESS not in str(erro.value)


def _credenciais() -> auth.Credenciais:
    return auth.Credenciais(
        client_id=falso.CLIENT_ID,
        id_do_computador="urn:uuid:abc",
        email="pessoa@exemplo.com",
        sujeito="sujeito-1",
        id_token="ID-TOKEN-SECRETO",
        access_token="velho",
        refresh_token="refresh-velho",
        escopos=("openid", auth.ESCOPO_PLANO),
        expira_em=falso.AGORA - 1,
    )


def test_renovar_troca_access_refresh_escopos_e_validade_juntos() -> None:
    corpo = {
        "access_token": "novo",
        "refresh_token": "refresh-novo",
        "expires_in": 1800,
        "scope": f"openid {auth.ESCOPO_PLANO}",
    }
    novas = auth.renovar(_credenciais(), cliente=_servidor(corpo), agora=falso.AGORA)
    assert novas.access_token == "novo" and novas.refresh_token == "refresh-novo"
    assert novas.expira_em == falso.AGORA + 1800
    assert novas.client_id == falso.CLIENT_ID and novas.email == "pessoa@exemplo.com"


@pytest.mark.parametrize("codigo", sorted(auth.CODIGOS_REFRESH_INUTILIZAVEL))
def test_refresh_inutilizavel_pede_novo_login(codigo: str) -> None:
    with pytest.raises(auth.SessaoExpirada):
        auth.renovar(_credenciais(), cliente=_servidor({"error": codigo}, 400), agora=falso.AGORA)


def test_falha_temporaria_na_renovacao_nao_e_sessao_expirada() -> None:
    with pytest.raises(auth.ErroLoginChatGPT) as erro:
        auth.renovar(_credenciais(), cliente=_servidor({"error": "server_error"}, 503))
    assert not isinstance(erro.value, auth.SessaoExpirada)

    def cair(_pedido: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("sem rede")

    with pytest.raises(auth.ErroLoginChatGPT) as erro2:
        auth.renovar(_credenciais(), cliente=_cliente(cair))
    assert not isinstance(erro2.value, auth.SessaoExpirada)


def test_rede_fora_ou_servidor_com_erro_e_rede_indisponivel() -> None:
    """O roteador só manda para o Foundry o que é `ConnectionError`."""

    def cair(_pedido: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("sem rede")

    for cliente in (_cliente(cair), _servidor({"error": "server_error"}, 503)):
        with pytest.raises(auth.RedeIndisponivel) as erro:
            auth.renovar(_credenciais(), cliente=cliente)
        assert isinstance(erro.value, ConnectionError)


def test_recusa_do_servidor_nao_vira_rede_indisponivel() -> None:
    with pytest.raises(auth.ErroLoginChatGPT) as erro:
        auth.renovar(_credenciais(), cliente=_servidor({"error": "invalid_request"}, 400))
    assert not isinstance(erro.value, (auth.RedeIndisponivel, auth.SessaoExpirada))


def test_credenciais_ida_e_volta_em_json() -> None:
    original = _credenciais()
    assert auth.Credenciais.de_json(original.em_json()) == original
    with pytest.raises(auth.ErroLoginChatGPT):
        auth.Credenciais.de_json("{quebrado")
