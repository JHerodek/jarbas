"""Testes do conector Teams Web com páginas sintéticas (sem rede, sem conta real)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from playwright.async_api import BrowserContext, Route

from alfred.browser import LoginRequiredError, PerfilNavegador
from alfred.browser.errors import PageChangedError
from alfred.connectors.teams_web import TeamsWebConnector, id_sintetico, url_do_teams
from chromium_teste import argumentos as argumentos_chromium

CHROMIUM_CONTEINER = "/opt/pw-browsers/chromium-1243/chrome-linux64/chrome"
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "pages"
LOGIN = "https://login.microsoftonline.com/common/oauth2/authorize"


def _ler(nome: str) -> str:
    return (FIXTURES / nome).read_text(encoding="utf-8")


def _perfil(pasta: Path, rotas: dict[str, str | None]) -> PerfilNavegador:
    """Páginas do Teams servidas pelo dicionário; `None` simula sessão expirada."""

    async def preparar(contexto: BrowserContext) -> None:
        async def responder(rota: Route) -> None:
            caminho = rota.request.url.split("teams.microsoft.com", 1)[-1].split("?")[0]
            if caminho not in rotas:
                await rota.abort()
                return
            corpo = rotas[caminho]
            if corpo is None:
                await rota.fulfill(status=302, headers={"location": LOGIN})
            else:
                await rota.fulfill(status=200, content_type="text/html; charset=utf-8", body=corpo)

        async def login(rota: Route) -> None:
            await rota.fulfill(
                status=200, content_type="text/html; charset=utf-8", body="<form></form>"
            )

        await contexto.route("**/*", lambda rota: rota.abort())
        await contexto.route("https://teams.microsoft.com/**", responder)
        await contexto.route("https://login.microsoftonline.com/**", login)

    executavel = CHROMIUM_CONTEINER if Path(CHROMIUM_CONTEINER).exists() else None
    argumentos = argumentos_chromium(executavel)
    return PerfilNavegador(
        pasta / "browser-profile",
        executavel=executavel,
        argumentos=argumentos,
        preparar_contexto=preparar,
    )


def _rotas() -> dict[str, str | None]:
    return {
        "/v2/": _ler("teams_chats.html"),
        "/v2/conversa/CH001": _ler("teams_chat_thread.html"),
    }


def test_url_do_teams_aceita_so_o_host_do_teams() -> None:
    assert url_do_teams("/v2/conversa/CH001") == "https://teams.microsoft.com/v2/conversa/CH001"
    assert url_do_teams("https://teams.microsoft.com.evil.test/x") is None
    assert url_do_teams("javascript:alert(1)") is None
    assert url_do_teams(None) is None


@pytest.mark.asyncio
async def test_lista_so_chats_com_novidade(tmp_path: Path) -> None:
    conector = TeamsWebConnector(_perfil(tmp_path, _rotas()))
    chats = await conector.listar_chats_com_novidades()
    nomes = [c.nome for c in chats]
    assert nomes == ["Equipe de projeto"]
    assert chats[0].previa == "Ana: podemos fechar o escopo?"
    assert chats[0].hora == "09:15"
    assert chats[0].nao_lida is True
    assert chats[0].url == "https://teams.microsoft.com/v2/conversa/CH001"


@pytest.mark.asyncio
async def test_le_mensagens_recentes_de_um_chat(tmp_path: Path) -> None:
    conector = TeamsWebConnector(_perfil(tmp_path, _rotas()))
    mensagens = await conector.ler_mensagens("CH001")
    assert [(m.autor, m.hora) for m in mensagens] == [
        ("Ana Exemplo", "09:10"),
        ("Bruno Exemplo", "09:14"),
    ]
    assert mensagens[1].texto == "Consigo até as 11h."
    assert [m.id for m in mensagens] == ["MSG1", "MSG2"]


@pytest.mark.asyncio
async def test_chat_inexistente_vira_page_changed(tmp_path: Path) -> None:
    conector = TeamsWebConnector(_perfil(tmp_path, _rotas()))
    with pytest.raises(PageChangedError, match="chat"):
        await conector.ler_mensagens("NAO_EXISTE")


@pytest.mark.asyncio
async def test_sessao_expirada_ao_abrir_chat_pede_login(tmp_path: Path) -> None:
    rotas = _rotas()
    rotas["/v2/conversa/CH001"] = None
    conector = TeamsWebConnector(_perfil(tmp_path, rotas))
    with pytest.raises(LoginRequiredError):
        await conector.ler_mensagens("CH001")


@pytest.mark.asyncio
async def test_lista_ausente_vira_page_changed(tmp_path: Path) -> None:
    rotas: dict[str, str | None] = {"/v2/": "<html><body>sem lista</body></html>"}
    conector = TeamsWebConnector(_perfil(tmp_path, rotas), tempo_limite_ms=1_500)
    with pytest.raises(PageChangedError):
        await conector.listar_chats_com_novidades()


def test_sync_gera_documentos_de_chats_com_novidade(tmp_path: Path) -> None:
    conector = TeamsWebConnector(_perfil(tmp_path, _rotas()))
    documentos: list[Any] = list(conector.sync())
    assert len(documentos) == 1
    assert documentos[0].doc_id == "teams_web:CH001"
    assert documentos[0].source == "teams_web"
    assert documentos[0].doc_type == "chat"


def test_is_connected_e_sync_status(tmp_path: Path) -> None:
    perfil = _perfil(tmp_path, {})
    conector = TeamsWebConnector(perfil)
    assert conector.is_connected() is False
    perfil.pasta.mkdir(parents=True)
    (perfil.pasta / "Preferences").write_text("{}", encoding="utf-8")
    assert conector.is_connected() is True
    assert conector.sync_status().state == "idle"


@pytest.mark.asyncio
async def test_limite_de_mensagens_guarda_as_mais_recentes(tmp_path: Path) -> None:
    thread = _ler("teams_chat_thread.html").replace(
        '<div role="listitem" data-mensagem-id="MSG1">',
        '<div role="listitem" data-mensagem-id="MSG0">'
        '<span aria-label="Autor">Carla Exemplo</span>'
        '<span aria-label="Hora">09:00</span>'
        '<div aria-label="Texto da mensagem">Bom dia</div></div>\n'
        '      <div role="listitem" data-mensagem-id="MSG1">',
        1,
    )
    rotas = {**_rotas(), "/v2/conversa/CH001": thread}
    conector = TeamsWebConnector(_perfil(tmp_path, rotas), limite_mensagens=2)

    mensagens = await conector.ler_mensagens("CH001")

    assert [m.id for m in mensagens] == ["MSG1", "MSG2"]


@pytest.mark.asyncio
async def test_mensagem_sem_id_na_pagina_recebe_id_estavel(tmp_path: Path) -> None:
    thread = (
        _ler("teams_chat_thread.html")
        .replace(' data-mensagem-id="MSG1"', "")
        .replace(' data-mensagem-id="MSG2"', "")
    )
    rotas = {**_rotas(), "/v2/conversa/CH001": thread}
    conector = TeamsWebConnector(_perfil(tmp_path, rotas))

    primeira = await conector.ler_mensagens("CH001")
    segunda = await conector.ler_mensagens("CH001")

    assert all(m.id.startswith("h:") for m in primeira)
    assert len({m.id for m in primeira}) == 2
    assert [m.id for m in primeira] == [m.id for m in segunda]
    assert id_sintetico("a", "09:00", "x") != id_sintetico("a", "09:00", "y")
