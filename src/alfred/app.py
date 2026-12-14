"""Entrada do Alfred (comando `alfred`).

Carrega a configuração, registra as extensões, sobe o servidor do OpenJarvis em
127.0.0.1 com o motor de nuvem (Gemini), serve a interface e abre o navegador.
"""

from __future__ import annotations

import os
import threading
import webbrowser
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from openjarvis.engine._stubs import InferenceEngine
from openjarvis.engine.cloud import CloudEngine
from openjarvis.server.app import create_app

from alfred.config import (
    VARIAVEL_CHAVE_GEMINI,
    ConfiguracaoAlfred,
    chave_gemini,
    criar_pastas,
    pasta_dados,
)
from alfred.extensions import registrar_extensoes
from alfred.storage.db import abrir, caminho_banco, ler_settings
from alfred.storage.migrate import migrar

HOST = "127.0.0.1"
PORTA = 8765
NOME_MOTOR = "gemini"
PASTA_INTERFACE = Path(__file__).resolve().parents[2] / "frontend" / "dist"

MENSAGEM_CHAVE_AUSENTE = (
    "Falta a chave do Gemini. Defina a variável de ambiente GEMINI_API_KEY "
    "ou informe a chave na tela de configurações e rode `alfred` de novo."
)


def construir_app(
    *,
    motor: InferenceEngine,
    modelo: str,
    pasta_interface: Path | None = None,
) -> FastAPI:
    """Monta a aplicação: extensões, servidor do OpenJarvis e interface estática."""
    registrar_extensoes()
    app: FastAPI = create_app(motor, modelo, engine_name=NOME_MOTOR)
    if pasta_interface is not None and (pasta_interface / "index.html").is_file():
        app.mount("/", StaticFiles(directory=pasta_interface, html=True), name="interface")
    return app


def _ler_chave_guardada(pasta: Path) -> dict[str, str]:
    """Lê a tabela `settings`, aplicando as migrações pendentes antes."""
    conexao = abrir(caminho_banco(pasta))
    try:
        migrar(conexao)
        return ler_settings(conexao)
    finally:
        conexao.close()


def main() -> None:
    """Ponto de entrada do comando `alfred`."""
    pasta = pasta_dados()
    criar_pastas(pasta)
    chave = chave_gemini(guardado=_ler_chave_guardada(pasta))
    if chave is None:
        print(MENSAGEM_CHAVE_AUSENTE)
        raise SystemExit(1)

    os.environ[VARIAVEL_CHAVE_GEMINI] = chave
    modelo = ConfiguracaoAlfred().modelos[NOME_MOTOR]
    app = construir_app(motor=CloudEngine(), modelo=modelo, pasta_interface=PASTA_INTERFACE)

    threading.Timer(1.5, webbrowser.open, args=(f"http://{HOST}:{PORTA}/",)).start()
    servidor = uvicorn.Server(uvicorn.Config(app, host=HOST, port=PORTA, log_level="info"))
    servidor.run()
