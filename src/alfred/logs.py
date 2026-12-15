"""Log do servidor: arquivo na pasta de dados, sem segredos nem nome de usuário.

O Electron já redireciona a saída do servidor para `alfred.log`, mas só com o que o Python
imprime. Aqui o próprio servidor grava `servidor.log` (rotativo, com avisos, erros e o
detalhe das falhas do motor) e a tela de configurações baixa esse arquivo.
"""

from __future__ import annotations

import logging
import platform
import sys
import threading
import time
from collections import deque
from collections.abc import Callable
from datetime import datetime
from importlib import metadata
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from alfred.chat import conferir_origem
from alfred.segredos import ocultar_segredos

NOME_ARQUIVO = "servidor.log"
PASTA_LOGS = "logs"
TAMANHO_MAXIMO_BYTES = 1_000_000
COPIAS = 2
LINHAS_DO_DOWNLOAD = 1500
_MARCA = "alfred-log-do-servidor"


class FormatadorSeguro(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return ocultar_segredos(super().format(record))


def caminho_do_log(pasta_dados: Path) -> Path:
    return pasta_dados / PASTA_LOGS / NOME_ARQUIVO


def configurar_logs(pasta_dados: Path) -> logging.Handler:
    """Liga o arquivo de log no logger raiz (uma vez) e devolve o handler."""
    raiz = logging.getLogger()
    for existente in raiz.handlers:
        if getattr(existente, "_marca", None) == _MARCA:
            return existente
    arquivo = caminho_do_log(pasta_dados)
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        arquivo, maxBytes=TAMANHO_MAXIMO_BYTES, backupCount=COPIAS, encoding="utf-8"
    )
    handler._marca = _MARCA  # type: ignore[attr-defined]
    handler.setFormatter(
        FormatadorSeguro("%(asctime)s %(levelname)s %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S")
    )
    raiz.addHandler(handler)
    if raiz.level == logging.NOTSET or raiz.level > logging.INFO:
        raiz.setLevel(logging.INFO)
    # Estes registram a URL de cada chamada; ficam só com avisos e erros.
    for nome in ("httpx", "httpcore", "hpack", "asyncio", "multipart"):
        logging.getLogger(nome).setLevel(logging.WARNING)
    # Ruído do SDK do Google que não indica problema ("AFC is enabled...", partes que não são
    # texto numa resposta com chamada de ferramenta) e escondia os avisos de verdade.
    logging.getLogger("google_genai.models").setLevel(logging.WARNING)
    logging.getLogger("google_genai.types").setLevel(logging.ERROR)
    _registrar_erros_nao_tratados()
    return handler


def _registrar_erros_nao_tratados() -> None:
    log = logging.getLogger("alfred")
    anterior = sys.excepthook

    def _sys(tipo: type[BaseException], valor: BaseException, tb: Any) -> None:
        log.critical("Erro não tratado.", exc_info=(tipo, valor, tb))
        anterior(tipo, valor, tb)

    def _thread(argumentos: threading.ExceptHookArgs) -> None:
        if argumentos.exc_value is not None:
            log.error(
                "Erro não tratado em uma thread.",
                exc_info=(argumentos.exc_type, argumentos.exc_value, argumentos.exc_traceback),
            )

    sys.excepthook = _sys
    threading.excepthook = _thread


def ler_final_do_log(pasta_dados: Path, linhas: int = LINHAS_DO_DOWNLOAD) -> str:
    arquivo = caminho_do_log(pasta_dados)
    if not arquivo.exists():
        return ""
    with arquivo.open(encoding="utf-8", errors="replace") as origem:
        final = deque(origem, maxlen=linhas)
    return ocultar_segredos("".join(final))


def _versao() -> str:
    try:
        return metadata.version("alfred")
    except metadata.PackageNotFoundError:
        return "desconhecida"


def montar_relatorio(pasta_dados: Path, linhas: int = LINHAS_DO_DOWNLOAD) -> str:
    """Cabeçalho (versão e sistema) mais o final do log, pronto para baixar e enviar."""
    cabecalho = (
        f"Alfred {_versao()} | Python {platform.python_version()} | {platform.platform()}\n"
        f"Gerado em {datetime.now():%Y-%m-%d %H:%M:%S}\n"
        "Chaves e o nome do usuário são ocultados neste arquivo.\n" + "-" * 60 + "\n"
    )
    corpo = ler_final_do_log(pasta_dados, linhas) or "(o log ainda está vazio)\n"
    return cabecalho + corpo


# A interface relata os erros que só ela vê (microfone, falha do chat): sem isso o log baixado
# não tem como mostrar por que um botão "não fez nada".
MAX_EVENTOS_DA_INTERFACE_POR_MINUTO = 30
_log_interface = logging.getLogger("alfred.interface")


class EventoDaInterface(BaseModel):
    origem: str = Field(max_length=40)
    mensagem: str = Field(max_length=600)


def registrar_rotas_log(
    app: FastAPI,
    *,
    pasta_dados: Path,
    origens: frozenset[str],
    relogio: Callable[[], float] = time.monotonic,
) -> None:
    """`GET /alfred/log` (baixar o log) e `POST /alfred/log/interface` (a tela relata um erro)."""
    recentes: deque[float] = deque()

    @app.post("/alfred/log/interface", status_code=204)
    def registrar_evento(evento: EventoDaInterface, request: Request) -> None:
        conferir_origem(request, origens)
        agora = relogio()
        while recentes and agora - recentes[0] >= 60.0:
            recentes.popleft()
        if len(recentes) >= MAX_EVENTOS_DA_INTERFACE_POR_MINUTO:
            return
        recentes.append(agora)
        # Quebras de linha viram espaço: o texto vem da tela e não pode forjar linhas de log.
        mensagem = " ".join(evento.mensagem.split())
        origem = " ".join(evento.origem.split())
        _log_interface.warning("Interface (%s): %s", origem, ocultar_segredos(mensagem))

    @app.get("/alfred/log")
    def baixar_log(request: Request) -> PlainTextResponse:
        conferir_origem(request, origens)
        return PlainTextResponse(
            montar_relatorio(pasta_dados),
            headers={"Content-Disposition": 'attachment; filename="alfred-log.txt"'},
        )
