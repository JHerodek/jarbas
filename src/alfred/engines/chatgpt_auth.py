"""Entrar com a conta do ChatGPT (uso do plano, em preview). Spec: specs/motor-openai/spec.md.

Fluxo OAuth 2 com PKCE para app local de código aberto, sem segredo de cliente, descrito em
https://developers.openai.com/siwc/token-sharing-open-source. Este módulo não abre navegador,
não escuta porta e não grava nada: monta o pedido, valida a volta e troca o código por tokens.
Quem guarda os tokens é `chatgpt_credenciais`; nada aqui escreve em log.

Segurança: `state`, `nonce` e o verificador PKCE são novos a cada tentativa; o ID token só é
aceito com assinatura RS256 conferida no JWKS da OpenAI, emissor, audiência (o `client_id`
emitido), validade e `nonce` corretos; sem o escopo `chatgpt.tokens.use.direct` o login é recusado.
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicNumbers

EMISSOR = "https://auth.openai.com"
URL_AUTORIZAR = f"{EMISSOR}/api/accounts/authorize"
URL_TOKEN = f"{EMISSOR}/api/accounts/oauth/token"
URL_JWKS = f"{EMISSOR}/.well-known/jwks.json"
RECURSO = "https://api.openai.com/v1"
CLIENT_ID_REGISTRO = "dynamic_agent_client"
ESCOPO_PLANO = "chatgpt.tokens.use.direct"
ESCOPOS = f"openid profile email offline_access resource.invoke {ESCOPO_PLANO}"
NOME_DO_APP = "Alfred"
CAMINHO_CALLBACK = "/auth/callback"
TIMEOUT_REDE_SEGUNDOS = 15.0
TOLERANCIA_RELOGIO_SEGUNDOS = 120

CODIGOS_REFRESH_INUTILIZAVEL = frozenset(
    {
        "invalid_grant",
        "invalid_refresh_token",
        "token_expired",
        "refresh_token_expired",
        "refresh_token_invalidated",
        "refresh_token_reused",
    }
)

MENSAGEM_SEM_PLANO = (
    "A OpenAI não liberou o uso do plano do ChatGPT para o Alfred. "
    "Entre de novo e aceite a permissão, ou use uma chave de API."
)
MENSAGEM_CALLBACK_INVALIDO = "A resposta do login não confere. Feche a aba e tente entrar de novo."
MENSAGEM_NEGADO = "Você não autorizou o Alfred. Para usar o ChatGPT, entre de novo e aceite."
MENSAGEM_REDE = "Não consegui falar com a OpenAI. Confira a internet e tente de novo."
MENSAGEM_TOKEN_INVALIDO = "A OpenAI devolveu um login inválido. Tente entrar de novo."
MENSAGEM_SESSAO_EXPIRADA = "O login com o ChatGPT expirou. Entre de novo nas Configurações."


class ErroLoginChatGPT(Exception):
    """Falha no login. A mensagem é curta, em pt-BR, e nunca traz token."""


class RedeIndisponivel(ErroLoginChatGPT, ConnectionError):
    """A OpenAI não respondeu (rede fora ou erro do servidor).

    É `ConnectionError` para o roteador tratar como falha recuperável e mandar o pedido ao
    Foundry Local, sem apagar o login.
    """


class SessaoExpirada(ErroLoginChatGPT):
    """O refresh token não serve mais: é preciso entrar de novo."""


def _b64url(dados: bytes) -> str:
    return base64.urlsafe_b64encode(dados).rstrip(b"=").decode("ascii")


def _b64url_decodificar(texto: str) -> bytes:
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


def novo_id_do_computador() -> str:
    """Identificador opaco e estável deste computador (`urn:uuid:...`), gerado uma vez."""
    import uuid

    return f"urn:uuid:{uuid.uuid4()}"


@dataclass(frozen=True)
class Tentativa:
    """Valores novos de uma tentativa de login; ficam só na memória até o callback voltar."""

    estado: str
    nonce: str
    verificador: str
    redirect_uri: str
    client_id: str
    id_do_computador: str

    @property
    def desafio(self) -> str:
        return _b64url(hashlib.sha256(self.verificador.encode("ascii")).digest())


def nova_tentativa(*, porta: int, id_do_computador: str, client_id: str | None = None) -> Tentativa:
    """Cria `state`, `nonce` e PKCE novos. `client_id` é o já emitido (reentrada), se houver."""
    return Tentativa(
        estado=secrets.token_urlsafe(32),
        nonce=secrets.token_urlsafe(32),
        verificador=secrets.token_urlsafe(64),
        redirect_uri=f"http://127.0.0.1:{porta}{CAMINHO_CALLBACK}",
        client_id=client_id or CLIENT_ID_REGISTRO,
        id_do_computador=id_do_computador,
    )


def url_de_autorizacao(tentativa: Tentativa, *, id_token_dica: str | None = None) -> str:
    """Endereço que o navegador do sistema abre. Todos os valores saem codificados."""
    parametros: dict[str, str] = {
        "response_type": "code",
        "client_id": tentativa.client_id,
        "redirect_uri": tentativa.redirect_uri,
        "scope": ESCOPOS,
        "resource": RECURSO,
        "state": tentativa.estado,
        "nonce": tentativa.nonce,
        "code_challenge": tentativa.desafio,
        "code_challenge_method": "S256",
        "ext_agent_host_id": tentativa.id_do_computador,
    }
    if tentativa.client_id == CLIENT_ID_REGISTRO:
        # O nome só vai no primeiro registro; na reentrada com o client_id emitido é omitido.
        parametros["agent_name_hint"] = NOME_DO_APP
    elif id_token_dica:
        parametros["id_token_hint"] = id_token_dica
    return f"{URL_AUTORIZAR}?{urlencode(parametros)}"


@dataclass(frozen=True)
class RetornoCallback:
    codigo: str
    client_id: str


def validar_callback(consulta: Mapping[str, str], tentativa: Tentativa) -> RetornoCallback:
    """Confere o que voltou no callback. Recusa `state` diferente e `client_id` trocado."""
    estado = consulta.get("state", "")
    if not secrets.compare_digest(estado.encode(), tentativa.estado.encode()):
        raise ErroLoginChatGPT(MENSAGEM_CALLBACK_INVALIDO)
    if consulta.get("error") == "access_denied":
        raise ErroLoginChatGPT(MENSAGEM_NEGADO)
    if consulta.get("error"):
        raise ErroLoginChatGPT(MENSAGEM_CALLBACK_INVALIDO)
    codigo = consulta.get("code", "")
    if not codigo:
        raise ErroLoginChatGPT(MENSAGEM_CALLBACK_INVALIDO)
    devolvido = consulta.get("client_id", "")
    if tentativa.client_id == CLIENT_ID_REGISTRO:
        # Registro novo: o callback traz o client_id emitido; sem ele o registro está incompleto.
        if not devolvido or devolvido == CLIENT_ID_REGISTRO:
            raise ErroLoginChatGPT(MENSAGEM_CALLBACK_INVALIDO)
        return RetornoCallback(codigo, devolvido)
    # Reentrada: se o callback trouxer outro client_id, recusa em vez de trocar o registro.
    if devolvido and devolvido != tentativa.client_id:
        raise ErroLoginChatGPT(MENSAGEM_CALLBACK_INVALIDO)
    return RetornoCallback(codigo, tentativa.client_id)


@dataclass(frozen=True)
class Credenciais:
    """O que fica guardado. Nunca vai a log, a rota nem ao motor."""

    client_id: str
    id_do_computador: str
    email: str
    sujeito: str
    id_token: str
    access_token: str
    refresh_token: str
    escopos: tuple[str, ...]
    expira_em: float

    def em_json(self) -> str:
        return json.dumps(
            {
                "client_id": self.client_id,
                "id_do_computador": self.id_do_computador,
                "email": self.email,
                "sujeito": self.sujeito,
                "id_token": self.id_token,
                "access_token": self.access_token,
                "refresh_token": self.refresh_token,
                "escopos": list(self.escopos),
                "expira_em": self.expira_em,
            }
        )

    @classmethod
    def de_json(cls, texto: str) -> Credenciais:
        try:
            dados = json.loads(texto)
            return cls(
                client_id=str(dados["client_id"]),
                id_do_computador=str(dados["id_do_computador"]),
                email=str(dados.get("email", "")),
                sujeito=str(dados["sujeito"]),
                id_token=str(dados.get("id_token", "")),
                access_token=str(dados["access_token"]),
                refresh_token=str(dados["refresh_token"]),
                escopos=tuple(str(e) for e in dados.get("escopos", [])),
                expira_em=float(dados["expira_em"]),
            )
        except (ValueError, KeyError, TypeError) as erro:
            raise ErroLoginChatGPT(MENSAGEM_TOKEN_INVALIDO) from erro

    def vencida(self, agora: float, folga: float = 60.0) -> bool:
        return agora + folga >= self.expira_em

    def __repr__(self) -> str:  # nunca expõe token por engano (log, traceback, depuração)
        return f"Credenciais(email={self.email!r}, client_id={self.client_id!r})"


def _chave_publica(jwks: Mapping[str, Any], kid: str | None) -> Any:
    for chave in jwks.get("keys", []):
        if chave.get("kty") != "RSA":
            continue
        if kid is not None and chave.get("kid") != kid:
            continue
        numeros = RSAPublicNumbers(
            int.from_bytes(_b64url_decodificar(chave["e"]), "big"),
            int.from_bytes(_b64url_decodificar(chave["n"]), "big"),
        )
        return numeros.public_key()
    raise ErroLoginChatGPT(MENSAGEM_TOKEN_INVALIDO)


def validar_id_token(
    id_token: str,
    *,
    jwks: Mapping[str, Any],
    client_id: str,
    nonce: str | None,
    agora: float,
) -> dict[str, Any]:
    """Confere assinatura RS256, emissor, audiência, validade e nonce. Devolve as claims."""
    try:
        cabecalho_b64, corpo_b64, assinatura_b64 = id_token.split(".")
        cabecalho = json.loads(_b64url_decodificar(cabecalho_b64))
        claims = json.loads(_b64url_decodificar(corpo_b64))
        assinatura = _b64url_decodificar(assinatura_b64)
    except (ValueError, json.JSONDecodeError) as erro:
        raise ErroLoginChatGPT(MENSAGEM_TOKEN_INVALIDO) from erro
    if not isinstance(cabecalho, dict) or not isinstance(claims, dict):
        raise ErroLoginChatGPT(MENSAGEM_TOKEN_INVALIDO)
    if cabecalho.get("alg") != "RS256":  # recusa "none" e qualquer outro algoritmo
        raise ErroLoginChatGPT(MENSAGEM_TOKEN_INVALIDO)
    chave = _chave_publica(jwks, cabecalho.get("kid"))
    try:
        chave.verify(
            assinatura,
            f"{cabecalho_b64}.{corpo_b64}".encode("ascii"),
            padding.PKCS1v15(),
            hashes.SHA256(),
        )
    except InvalidSignature as erro:
        raise ErroLoginChatGPT(MENSAGEM_TOKEN_INVALIDO) from erro
    audiencia = claims.get("aud")
    audiencias = audiencia if isinstance(audiencia, list) else [audiencia]
    expira = claims.get("exp")
    if (
        claims.get("iss") != EMISSOR
        or client_id not in audiencias
        or not isinstance(expira, (int, float))
        or agora - TOLERANCIA_RELOGIO_SEGUNDOS >= float(expira)
        or not claims.get("sub")
        or (nonce is not None and claims.get("nonce") != nonce)
    ):
        raise ErroLoginChatGPT(MENSAGEM_TOKEN_INVALIDO)
    return claims


def _escopos_da_resposta(dados: Mapping[str, Any]) -> tuple[str, ...]:
    bruto = dados.get("scope", "")
    return tuple(sorted(str(bruto).split())) if isinstance(bruto, str) else ()


def _json_da_resposta(resposta: httpx.Response) -> dict[str, Any]:
    try:
        dados = resposta.json()
    except ValueError:
        return {}
    return dados if isinstance(dados, dict) else {}


def _post_token(cliente: httpx.Client, formulario: dict[str, str]) -> httpx.Response:
    try:
        return cliente.post(
            URL_TOKEN,
            data=formulario,
            headers={"accept": "application/json"},
            timeout=TIMEOUT_REDE_SEGUNDOS,
            follow_redirects=False,
        )
    except httpx.HTTPError as erro:
        raise RedeIndisponivel(MENSAGEM_REDE) from erro


def _buscar_jwks(cliente: httpx.Client) -> dict[str, Any]:
    try:
        resposta = cliente.get(URL_JWKS, timeout=TIMEOUT_REDE_SEGUNDOS, follow_redirects=False)
    except httpx.HTTPError as erro:
        raise RedeIndisponivel(MENSAGEM_REDE) from erro
    dados = _json_da_resposta(resposta)
    if resposta.status_code != 200 or "keys" not in dados:
        raise ErroLoginChatGPT(MENSAGEM_TOKEN_INVALIDO)
    return dados


def trocar_codigo(
    retorno: RetornoCallback,
    tentativa: Tentativa,
    *,
    cliente: httpx.Client,
    agora: float | None = None,
) -> Credenciais:
    """Troca o código por tokens, valida o ID token e o escopo do plano."""
    resposta = _post_token(
        cliente,
        {
            "grant_type": "authorization_code",
            "code": retorno.codigo,
            "redirect_uri": tentativa.redirect_uri,
            "client_id": retorno.client_id,
            "code_verifier": tentativa.verificador,
            "resource": RECURSO,
        },
    )
    dados = _json_da_resposta(resposta)
    if resposta.status_code != 200:
        raise ErroLoginChatGPT(MENSAGEM_TOKEN_INVALIDO)
    momento = time.time() if agora is None else agora
    try:
        id_token = str(dados["id_token"])
        access = str(dados["access_token"])
        refresh = str(dados["refresh_token"])
        expira_em = momento + float(dados["expires_in"])
    except (KeyError, TypeError, ValueError) as erro:
        raise ErroLoginChatGPT(MENSAGEM_TOKEN_INVALIDO) from erro
    escopos = _escopos_da_resposta(dados)
    claims = validar_id_token(
        id_token,
        jwks=_buscar_jwks(cliente),
        client_id=retorno.client_id,
        nonce=tentativa.nonce,
        agora=momento,
    )
    # Um ID token válido sozinho não autoriza o uso do plano.
    if ESCOPO_PLANO not in escopos:
        raise ErroLoginChatGPT(MENSAGEM_SEM_PLANO)
    return Credenciais(
        client_id=retorno.client_id,
        id_do_computador=tentativa.id_do_computador,
        email=str(claims.get("email", "")),
        sujeito=str(claims["sub"]),
        id_token=id_token,
        access_token=access,
        refresh_token=refresh,
        escopos=escopos,
        expira_em=expira_em,
    )


def renovar(
    atuais: Credenciais, *, cliente: httpx.Client, agora: float | None = None
) -> Credenciais:
    """Renova o acesso. Troca access, refresh, escopos e validade juntos (o refresh rotaciona).

    Falha de rede ou da OpenAI não apaga nada: levanta `ErroLoginChatGPT`. Só um refresh token
    inutilizável levanta `SessaoExpirada`, e quem chama decide apagar as credenciais.
    """
    resposta = _post_token(
        cliente,
        {
            "grant_type": "refresh_token",
            "refresh_token": atuais.refresh_token,
            "client_id": atuais.client_id,
        },
    )
    dados = _json_da_resposta(resposta)
    if resposta.status_code != 200:
        codigo = str(dados.get("error") or dados.get("code") or "")
        if codigo in CODIGOS_REFRESH_INUTILIZAVEL:
            raise SessaoExpirada(MENSAGEM_SESSAO_EXPIRADA)
        if resposta.status_code == 429 or resposta.status_code >= 500:
            raise RedeIndisponivel(MENSAGEM_REDE)
        raise ErroLoginChatGPT(MENSAGEM_REDE)
    momento = time.time() if agora is None else agora
    try:
        novo_access = str(dados["access_token"])
        novo_refresh = str(dados["refresh_token"])
        expira_em = momento + float(dados["expires_in"])
    except (KeyError, TypeError, ValueError) as erro:
        raise ErroLoginChatGPT(MENSAGEM_TOKEN_INVALIDO) from erro
    escopos = _escopos_da_resposta(dados) or atuais.escopos
    if ESCOPO_PLANO not in escopos:
        raise SessaoExpirada(MENSAGEM_SEM_PLANO)
    return Credenciais(
        client_id=atuais.client_id,
        id_do_computador=atuais.id_do_computador,
        email=atuais.email,
        sujeito=atuais.sujeito,
        id_token=str(dados.get("id_token") or atuais.id_token),
        access_token=novo_access,
        refresh_token=novo_refresh,
        escopos=escopos,
        expira_em=expira_em,
    )
