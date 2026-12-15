"""Motor Foundry Local: inferência offline em `localhost`, pela API compatível com OpenAI.

O endereço muda a cada execução: é descoberto com `foundry service status`
(argumentos fixos, sem shell); se o serviço estiver parado, ele é iniciado com
`foundry service start`. Só `localhost` e `127.0.0.1` são aceitos.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from collections.abc import Callable
from urllib.parse import urlsplit

from openjarvis.engine._openai_compat import _OpenAICompatibleEngine

from alfred.ambiente import ambiente_sem_segredos

COMANDO_STATUS: tuple[str, ...] = ("foundry", "service", "status")
COMANDO_INICIAR: tuple[str, ...] = ("foundry", "service", "start")
HOSTS_PERMITIDOS: frozenset[str] = frozenset({"localhost", "127.0.0.1"})
MODELO_PADRAO = "qwen3-4b"  # apelido a confirmar no catálogo do Foundry (ver PR)
TIMEOUT_STATUS_SEGUNDOS = 10.0
TIMEOUT_INICIAR_SEGUNDOS = 90.0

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


def ambiente_do_foundry(
    base: dict[str, str] | None = None, plataforma: str | None = None
) -> dict[str, str]:
    """Ambiente do comando `foundry`, sem segredos e com a pasta dos atalhos do Windows no PATH.

    O `foundry` instalado pela loja ou pelo winget é um atalho em `WindowsApps`; um processo
    aberto por outro programa nem sempre recebe essa pasta no PATH.
    """
    ambiente = ambiente_sem_segredos(base)
    if (sys.platform if plataforma is None else plataforma) != "win32":
        return ambiente
    local = ambiente.get("LOCALAPPDATA")
    if not local:
        return ambiente
    atalhos = f"{local}\\Microsoft\\WindowsApps"
    chave = next((k for k in ambiente if k.upper() == "PATH"), "PATH")
    partes = ambiente.get(chave, "").split(";")
    if atalhos.lower() not in (parte.lower() for parte in partes):
        ambiente[chave] = ";".join([*(p for p in partes if p), atalhos])
    return ambiente


def _rodar(comando: tuple[str, ...], executar: Executor, timeout: float) -> str:
    """Roda um comando fixo do Foundry (sem shell) e devolve stdout e stderr juntos."""
    try:
        resultado = executar(
            list(comando),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            errors="replace",
            env=ambiente_do_foundry(),
        )
    except FileNotFoundError as erro:
        raise ErroFoundry(
            "O Foundry Local não está instalado ou não está no PATH. "
            "Instale-o ou use o motor online."
        ) from erro
    except subprocess.TimeoutExpired as erro:
        raise ErroFoundry("O Foundry Local não respondeu a tempo.") from erro
    return f"{resultado.stdout}\n{resultado.stderr}"


def descobrir_endereco(executar: Executor = subprocess.run) -> str:
    """Devolve o endereço local do Foundry, subindo o serviço se ele estiver parado.

    Roda `foundry service status`; sem endereço na saída, roda `foundry service start` e
    consulta de novo. Os dois comandos têm argumentos fixos e não passam por shell.
    """
    saida = _rodar(COMANDO_STATUS, executar, TIMEOUT_STATUS_SEGUNDOS)
    if _PADRAO_URL.search(saida) is None:
        _rodar(COMANDO_INICIAR, executar, TIMEOUT_INICIAR_SEGUNDOS)
        saida = _rodar(COMANDO_STATUS, executar, TIMEOUT_STATUS_SEGUNDOS)
    return endereco_da_saida(saida)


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
