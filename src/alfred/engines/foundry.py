"""Motor Foundry Local: inferência offline em `localhost`, pela API compatível com OpenAI.

O endereço muda a cada execução: é descoberto com `foundry service status`
(argumentos fixos, sem shell). Só `localhost` e `127.0.0.1` são aceitos.
"""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Callable
from urllib.parse import urlsplit

from openjarvis.engine._openai_compat import _OpenAICompatibleEngine

COMANDO_STATUS: tuple[str, ...] = ("foundry", "service", "status")
HOSTS_PERMITIDOS: frozenset[str] = frozenset({"localhost", "127.0.0.1"})
MODELO_PADRAO = "qwen3-4b"  # apelido a confirmar no catálogo do Foundry (ver PR)
TIMEOUT_STATUS_SEGUNDOS = 10.0

_PADRAO_URL = re.compile(r"https?://[^\s'\"<>]+")

Executor = Callable[..., subprocess.CompletedProcess[str]]


class ErroFoundry(Exception):
    """Foundry Local ausente, fora do ar ou com endereço não permitido. Mensagem para o usuário."""


def validar_localhost(url: str) -> str:
    """Devolve a URL base (`http://host:porta`) se o host for local. Caso contrário, recusa."""
    partes = urlsplit(url.strip())
    if partes.scheme not in ("http", "https") or partes.hostname is None:
        raise ErroFoundry(f"Endereço do Foundry Local inválido: {url}")
    if partes.hostname not in HOSTS_PERMITIDOS:
        raise ErroFoundry(
            f"O Foundry Local só aceita endereços locais, mas o endereço era {partes.hostname}."
        )
    porta = f":{partes.port}" if partes.port else ""
    return f"{partes.scheme}://{partes.hostname}{porta}"


def endereco_da_saida(saida: str) -> str:
    """Extrai o primeiro endereço HTTP da saída de `foundry service status`."""
    encontrado = _PADRAO_URL.search(saida)
    if encontrado is None:
        raise ErroFoundry("O Foundry Local não informou o endereço do serviço.")
    return validar_localhost(encontrado.group(0))


def descobrir_endereco(executar: Executor = subprocess.run) -> str:
    """Roda `foundry service status` com argumentos fixos e devolve o endereço local."""
    try:
        resultado = executar(
            list(COMANDO_STATUS),
            capture_output=True,
            text=True,
            timeout=TIMEOUT_STATUS_SEGUNDOS,
            check=False,
        )
    except FileNotFoundError as erro:
        raise ErroFoundry(
            "O Foundry Local não está instalado ou não está no PATH. "
            "Instale-o ou use o motor online."
        ) from erro
    except subprocess.TimeoutExpired as erro:
        raise ErroFoundry("O Foundry Local não respondeu a tempo.") from erro
    return endereco_da_saida(f"{resultado.stdout}\n{resultado.stderr}")


# O OpenJarvis não tem tipos para a base; o mypy a vê como Any.
class FoundryEngine(_OpenAICompatibleEngine):  # type: ignore[misc]
    """Motor Foundry Local. Endereço: `host`, depois `FOUNDRY_HOST`, depois descoberta local."""

    engine_id = "foundry"
    _api_prefix = "/v1"
    _default_host = "http://127.0.0.1"

    def __init__(
        self,
        host: str | None = None,
        *,
        api_key: str | None = None,
        timeout: float = 600.0,
        executar: Executor = subprocess.run,
    ) -> None:
        endereco = host or os.environ.get("FOUNDRY_HOST") or descobrir_endereco(executar)
        super().__init__(validar_localhost(endereco), api_key=api_key, timeout=timeout)
