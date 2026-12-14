"""Entrada do Alfred (comando `alfred`).

Carrega a configuração, registra as extensões, sobe o servidor do OpenJarvis em
127.0.0.1 com o motor ativo da configuração (preset em `alfred.engines`),
serve a interface e abre o navegador.
"""

from __future__ import annotations

import os
import sqlite3
import threading
import webbrowser
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from openjarvis.engine._stubs import InferenceEngine
from openjarvis.server.app import create_app

from alfred.browser.profile import PerfilNavegador
from alfred.channels import CanalWhatsApp, estado_do_pareamento
from alfred.config import ConfiguracaoAlfred, criar_pastas, pasta_dados
from alfred.configuracoes import LoginM365, registrar_rotas
from alfred.engines import (
    ErroChaveAusente,
    ErroPreset,
    criar_motor_nuvem,
    preparar_ambiente,
    resolver,
)
from alfred.engines.foundry import MODELO_PADRAO as MODELO_LOCAL
from alfred.engines.foundry import ErroFoundry, FoundryEngine
from alfred.engines.router import RoteadorMotores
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
    estado_motor: Callable[[], dict[str, Any]] | None = None,
    canal_whatsapp: CanalWhatsApp | None = None,
    abrir_banco: Callable[[], sqlite3.Connection] | None = None,
    login_m365: LoginM365 | None = None,
    ambiente: Mapping[str, str] | None = None,
) -> FastAPI:
    """Monta a aplicação: extensões, servidor do OpenJarvis, estado do motor e interface."""
    registrar_extensoes()
    app: FastAPI = create_app(motor, modelo, engine_name=nome_motor)

    @app.get("/alfred/motor")
    def estado_do_motor() -> dict[str, Any]:
        if estado_motor is not None:
            return estado_motor()
        return {"motor": nome_motor, "modelo_local": None, "nuvem_online": None}

    @app.get("/alfred/whatsapp/pareamento")
    def estado_do_pareamento_whatsapp() -> dict[str, Any]:
        return estado_do_pareamento(canal_whatsapp)

    if abrir_banco is not None and login_m365 is not None:
        registrar_rotas(
            app,
            abrir_banco=abrir_banco,
            login_m365=login_m365,
            ambiente=os.environ if ambiente is None else ambiente,
        )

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


def _abrir_banco_migrado(pasta: Path) -> sqlite3.Connection:
    """Conexão nova com o banco do Alfred, com as migrações aplicadas."""
    conexao = abrir(caminho_banco(pasta))
    migrar(conexao)
    return conexao


def _motor_local_ou_none() -> FoundryEngine | None:
    """Foundry Local se estiver instalado e no ar; caso contrário, None (modo só online)."""
    try:
        return FoundryEngine()
    except ErroFoundry:
        return None


def main() -> None:
    """Ponto de entrada do comando `alfred`."""
    pasta = pasta_dados()
    criar_pastas(pasta)
    # A tela mostra só a variável do usuário; `preparar_ambiente` copia a chave guardada para
    # `os.environ` e isso não pode passar por variável do usuário.
    ambiente_do_usuario = dict(os.environ)
    modelo: str
    nome_motor: str
    try:
        resolvido = resolver(
            ConfiguracaoAlfred().motor_ativo,
            ambiente=os.environ,
            guardado=_ler_chave_guardada(pasta),
        )
    except ErroChaveAusente as erro:
        # Sem chave o app sobe mesmo assim: a tela de configurações é onde a chave é informada,
        # e o chat usa o Foundry Local, se houver.
        print(f"{erro} Enquanto isso, o Alfred abre só com o Foundry Local.")
        modelo, nome_motor = erro.modelo, erro.nome
    except ErroPreset as erro:
        print(str(erro))
        raise SystemExit(1) from erro
    else:
        preparar_ambiente(resolvido)
        modelo, nome_motor = resolvido.modelo, resolvido.nome

    roteador = RoteadorMotores(
        criar_motor_nuvem(), _motor_local_ou_none(), modelo_local=MODELO_LOCAL
    )
    app = construir_app(
        motor=roteador,
        modelo=modelo,
        nome_motor=nome_motor,
        pasta_interface=PASTA_INTERFACE,
        estado_motor=roteador.estado,
        abrir_banco=lambda: _abrir_banco_migrado(pasta),
        login_m365=LoginM365(PerfilNavegador(pasta / "browser-profile")),
        ambiente=ambiente_do_usuario,
    )

    threading.Timer(1.5, webbrowser.open, args=(f"http://{HOST}:{PORTA}/",)).start()
    servidor = uvicorn.Server(uvicorn.Config(app, host=HOST, port=PORTA, log_level="info"))
    servidor.run()
