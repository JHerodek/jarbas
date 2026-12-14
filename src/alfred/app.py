"""Entrada do Alfred (comando `alfred`).

Carrega a configuração, registra as extensões, sobe o servidor do OpenJarvis em
127.0.0.1 com o motor ativo da configuração (preset em `alfred.engines`),
serve a interface e abre o navegador.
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
from openjarvis.server.app import create_app

from alfred.config import ConfiguracaoAlfred, criar_pastas, pasta_dados
from alfred.engines import ErroPreset, criar_motor_nuvem, preparar_ambiente, resolver
from alfred.extensions import registrar_extensoes
from alfred.storage.db import abrir, caminho_banco, ler_settings
from alfred.storage.migrate import migrar

HOST = "127.0.0.1"
PORTA = 8765
PASTA_INTERFACE = Path(__file__).resolve().parents[2] / "frontend" / "dist"


def construir_app(
    *,
    motor: InferenceEngine,
    modelo: str,
    nome_motor: str = "nuvem",
    pasta_interface: Path | None = None,
) -> FastAPI:
    """Monta a aplicação: extensões, servidor do OpenJarvis e interface estática."""
    registrar_extensoes()
    app: FastAPI = create_app(motor, modelo, engine_name=nome_motor)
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
    try:
        resolvido = resolver(
            ConfiguracaoAlfred().motor_ativo,
            ambiente=os.environ,
            guardado=_ler_chave_guardada(pasta),
        )
    except ErroPreset as erro:
        print(str(erro))
        raise SystemExit(1) from erro

    preparar_ambiente(resolvido)
    app = construir_app(
        motor=criar_motor_nuvem(),
        modelo=resolvido.modelo,
        nome_motor=resolvido.nome,
        pasta_interface=PASTA_INTERFACE,
    )

    threading.Timer(1.5, webbrowser.open, args=(f"http://{HOST}:{PORTA}/",)).start()
    servidor = uvicorn.Server(uvicorn.Config(app, host=HOST, port=PORTA, log_level="info"))
    servidor.run()
