"""Peças falsas para testar o login com o ChatGPT sem rede: chave RSA, JWKS e ID tokens."""

from __future__ import annotations

import base64
import json
from typing import Any

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from alfred.engines import chatgpt_auth as auth

_CHAVE = rsa.generate_private_key(public_exponent=65537, key_size=2048)
KID = "chave-de-teste"
AGORA = 1_800_000_000.0
CLIENT_ID = "oaiapp_teste"
ACCESS = "ACCESS-TOKEN-SECRETO-123"
REFRESH = "REFRESH-TOKEN-SECRETO-456"
SEGREDOS = (ACCESS, REFRESH, "ID-TOKEN-SECRETO")


def _b64(dados: bytes) -> str:
    return base64.urlsafe_b64encode(dados).rstrip(b"=").decode()


def _inteiro(n: int) -> str:
    return _b64(n.to_bytes((n.bit_length() + 7) // 8, "big"))


def jwks() -> dict[str, Any]:
    numeros = _CHAVE.public_key().public_numbers()
    return {
        "keys": [
            {
                "kty": "RSA",
                "kid": KID,
                "alg": "RS256",
                "n": _inteiro(numeros.n),
                "e": _inteiro(numeros.e),
            }
        ]
    }


def id_token(
    *,
    nonce: str,
    audiencia: str = CLIENT_ID,
    emissor: str = auth.EMISSOR,
    expira: float = AGORA + 3600,
    algoritmo: str = "RS256",
    assinar: bool = True,
    email: str = "pessoa@exemplo.com",
) -> str:
    cabecalho = _b64(json.dumps({"alg": algoritmo, "kid": KID, "typ": "JWT"}).encode())
    corpo = _b64(
        json.dumps(
            {
                "iss": emissor,
                "aud": audiencia,
                "exp": expira,
                "sub": "sujeito-1",
                "nonce": nonce,
                "email": email,
            }
        ).encode()
    )
    assinatura = (
        _CHAVE.sign(f"{cabecalho}.{corpo}".encode(), padding.PKCS1v15(), hashes.SHA256())
        if assinar
        else b"x"
    )
    return f"{cabecalho}.{corpo}.{_b64(assinatura)}"


def resposta_de_token(
    nonce: str, *, escopo: str = f"openid email offline_access {auth.ESCOPO_PLANO}", **extra: Any
) -> dict[str, Any]:
    return {
        "access_token": ACCESS,
        "refresh_token": REFRESH,
        "id_token": id_token(nonce=nonce, **extra),
        "token_type": "Bearer",
        "expires_in": 3600,
        "scope": escopo,
    }
