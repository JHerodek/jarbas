"""Diagnóstico: testa, no computador do usuário, cada peça de que o Alfred depende.

Cada verificação diz o que foi testado e o resultado em português. Nada sai daqui além de
chamadas ao Google (a chave vai só no cabeçalho) e nenhum segredo entra no resultado.
"""

from __future__ import annotations

import os
import shutil
import socket
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Protocol

import httpx
from fastapi import FastAPI, Request

from alfred.chat import conferir_origem
from alfred.configuracoes import (
    CHAVE_GEMINI,
    URL_TESTE_CHAVE,
    ErroConfiguracao,
    testar_chave_gemini,
)
from alfred.engines.foundry import ErroFoundry, FoundryEngine
from alfred.engines.router import HOST_SONDA, PORTA_SONDA

TIMEOUT_TCP_SEGUNDOS = 4.0
TIMEOUT_HTTPS_SEGUNDOS = 6.0
VARIAVEIS_DE_PROXY = ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY")


@dataclass(frozen=True)
class Verificacao:
    """`ok` é True (funciona), False (falha) ou None (opcional e ausente)."""

    id: str
    titulo: str
    ok: bool | None
    detalhe: str


class _ServicosDoDiagnostico(Protocol):
    def configuracoes_guardadas(self) -> dict[str, str]: ...
    def integracao_ligada(self, nome: str) -> bool: ...
    def erro_whatsapp(self) -> str | None: ...


def _tcp_direto() -> None:
    with socket.create_connection((HOST_SONDA, PORTA_SONDA), timeout=TIMEOUT_TCP_SEGUNDOS):
        return


def _sem_usuario(caminho: str) -> str:
    """Troca a pasta pessoal por `~` para o resultado poder ser copiado sem o nome do usuário."""
    casa = str(Path.home())
    return caminho.replace(casa, "~") if casa else caminho


def verificar_internet(
    cliente: httpx.Client,
    *,
    tcp: Callable[[], None] = _tcp_direto,
    ambiente: Mapping[str, str] | None = None,
) -> Verificacao:
    """Conexão com o Google: TCP direto (o que a sonda faz) e HTTPS (o que o Gemini usa)."""
    ambiente = os.environ if ambiente is None else ambiente
    proxy = "sim" if any(ambiente.get(nome) for nome in VARIAVEIS_DE_PROXY) else "não"
    try:
        tcp()
        direto = "ok"
    except OSError as erro:
        direto = f"falhou ({type(erro).__name__})"
    try:
        status = cliente.get(URL_TESTE_CHAVE).status_code
        https = f"ok (resposta {status})"
        alcancou = True
    except httpx.HTTPError as erro:
        https = f"falhou ({type(erro).__name__})"
        alcancou = False
    detalhe = f"Conexão direta: {direto}. HTTPS: {https}. Proxy no ambiente: {proxy}."
    if not alcancou:
        detalhe += " Confira a internet, a VPN ou o proxy."
    return Verificacao("internet", "Conexão com o Google", alcancou, detalhe)


def verificar_chave(chave: str | None, testar: Callable[[str], bool]) -> Verificacao:
    titulo = "Chave do Gemini"
    if not chave:
        return Verificacao("chave", titulo, False, "Não há chave. Informe uma em Configurações.")
    try:
        aceita = testar(chave)
    except ErroConfiguracao as erro:
        return Verificacao("chave", titulo, False, str(erro))
    if aceita:
        return Verificacao("chave", titulo, True, "O Google aceitou a chave.")
    return Verificacao("chave", titulo, None, "Não consegui testar a chave agora (sem conexão?).")


def verificar_foundry(obter_motor: Callable[[], object | None]) -> Verificacao:
    titulo = "Foundry Local (motor offline)"
    try:
        motor = obter_motor()
    except ErroFoundry as erro:
        # O motivo (não está no PATH, serviço sem endereço...) é o que ajuda a corrigir.
        return Verificacao("foundry", titulo, None, f"{erro} É opcional: serve de reserva offline.")
    if motor is None:
        return Verificacao(
            "foundry", titulo, None, "Não encontrado. É opcional: serve de reserva sem internet."
        )
    return Verificacao("foundry", titulo, True, "Encontrado e no ar.")


def verificar_chromium(
    caminho_do_executavel: Callable[[], str], abrir: Callable[[], None] | None = None
) -> Verificacao:
    titulo = "Navegador do Outlook e do Teams (Chromium)"
    try:
        caminho = caminho_do_executavel()
    except Exception as erro:  # o Playwright pode falhar de muitas formas ao se iniciar
        return Verificacao(
            "chromium", titulo, False, f"Não consegui iniciar o Playwright ({type(erro).__name__})."
        )
    if Path(caminho).exists():
        if abrir is not None:
            try:
                abrir()
            except Exception as erro:  # o navegador pode não iniciar por muitos motivos
                return Verificacao(
                    "chromium",
                    titulo,
                    False,
                    f"Chromium encontrado, mas não abriu ({type(erro).__name__}). "
                    "O login do Microsoft 365 precisa que ele abra.",
                )
            return Verificacao("chromium", titulo, True, "Chromium encontrado e abriu sem erro.")
        return Verificacao("chromium", titulo, True, "Chromium encontrado.")
    return Verificacao(
        "chromium", titulo, False, f"Chromium não encontrado em {_sem_usuario(caminho)}."
    )


def verificar_whatsapp(ligado: bool, erro: str | None) -> Verificacao:
    titulo = "WhatsApp"
    if erro:
        return Verificacao("whatsapp", titulo, False, erro)
    if not ligado:
        return Verificacao(
            "whatsapp", titulo, None, "Desligado. Ligue na aba WhatsApp para gerar o código."
        )
    return Verificacao("whatsapp", titulo, True, "Ligado, sem erro registrado.")


def verificar_ponte_whatsapp(ligado: bool, node: str | None, ponte_pronta: bool) -> Verificacao:
    """Node.js e a ponte compilada, que o WhatsApp precisa para conectar."""
    titulo = "Ponte do WhatsApp (Node.js)"
    if node is None:
        detalhe = "Node.js não encontrado: o WhatsApp não conecta. Reinstale o Alfred."
    elif not ponte_pronta:
        detalhe = (
            "Node.js ok, mas a ponte compilada não está na pasta de dados. Reinstale o Alfred."
        )
    else:
        return Verificacao("ponte_whatsapp", titulo, True, "Node.js e ponte encontrados.")
    return Verificacao("ponte_whatsapp", titulo, False if ligado else None, detalhe)


def _ponte_pronta() -> bool:
    from openjarvis.channels.whatsapp_baileys import _DEFAULT_RUNTIME_DIR

    pasta = Path(_DEFAULT_RUNTIME_DIR)
    return (pasta / "dist" / "bridge.js").exists() and (pasta / "node_modules").exists()


def _abrir_chromium_de_teste() -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        navegador = p.chromium.launch(headless=True, timeout=20_000)
        try:
            navegador.new_page().close()
        finally:
            navegador.close()


def _executavel_do_chromium() -> str:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        return str(p.chromium.executable_path)


def _motor_local() -> object | None:
    return FoundryEngine()


def rodar_diagnostico(
    servicos: _ServicosDoDiagnostico,
    *,
    ambiente: Mapping[str, str] | None = None,
    cliente: httpx.Client | None = None,
    tcp: Callable[[], None] = _tcp_direto,
    testar: Callable[[str], bool] = testar_chave_gemini,
    chromium: Callable[[], str] = _executavel_do_chromium,
    motor_local: Callable[[], object | None] = _motor_local,
    node: Callable[[], str | None] = lambda: shutil.which("node"),
    ponte_pronta: Callable[[], bool] = _ponte_pronta,
    abrir_chromium: Callable[[], None] | None = _abrir_chromium_de_teste,
) -> list[Verificacao]:
    ambiente = os.environ if ambiente is None else ambiente
    dono = cliente is None
    http = cliente or httpx.Client(timeout=TIMEOUT_HTTPS_SEGUNDOS)
    try:
        chave = (
            ambiente.get(CHAVE_GEMINI) or ""
        ).strip() or servicos.configuracoes_guardadas().get(CHAVE_GEMINI, "").strip()
        return [
            verificar_internet(http, tcp=tcp, ambiente=ambiente),
            verificar_chave(chave or None, testar),
            verificar_foundry(motor_local),
            verificar_chromium(chromium, abrir_chromium),
            verificar_whatsapp(
                servicos.integracao_ligada("whatsapp_baileys"), servicos.erro_whatsapp()
            ),
            verificar_ponte_whatsapp(
                servicos.integracao_ligada("whatsapp_baileys"), node(), ponte_pronta()
            ),
        ]
    finally:
        if dono:
            http.close()


def registrar_rotas_diagnostico(
    app: FastAPI,
    *,
    servicos: _ServicosDoDiagnostico,
    origens: frozenset[str],
    **injetados: Any,
) -> None:
    """`GET /alfred/diagnostico`. `injetados` existe para os testes não usarem rede."""

    @app.get("/alfred/diagnostico")
    def diagnostico(request: Request) -> dict[str, Any]:
        conferir_origem(request, origens)
        return {"verificacoes": [asdict(v) for v in rodar_diagnostico(servicos, **injetados)]}
