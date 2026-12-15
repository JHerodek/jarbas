"""Testes do conector Outlook Web com páginas sintéticas (sem rede, sem conta real)."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.async_api import BrowserContext, Route

from alfred.browser import LoginRequiredError, PerfilNavegador
from alfred.browser.errors import PageChangedError
from alfred.connectors import OutlookWebConnector, url_do_outlook
from chromium_teste import argumentos as argumentos_chromium

CHROMIUM_CONTEINER = "/opt/pw-browsers/chromium-1243/chrome-linux64/chrome"
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "pages"
LOGIN = "https://login.microsoftonline.com/common/oauth2/authorize"


def _ler(nome: str) -> str:
    return (FIXTURES / nome).read_text(encoding="utf-8")


def _perfil(pasta: Path, rotas: dict[str, str | None]) -> PerfilNavegador:
    """Perfil cujas páginas do Outlook são servidas pelo dicionário `rotas`.

    Valor `None` simula sessão expirada (redireciona para o login). Caminho sem
    rota é abortado, para que nenhum teste toque a rede.
    """

    async def preparar(contexto: BrowserContext) -> None:
        async def responder(rota: Route) -> None:
            caminho = rota.request.url.split("outlook.office.com", 1)[-1].split("?")[0]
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
        await contexto.route("https://outlook.office.com/**", responder)
        await contexto.route("https://login.microsoftonline.com/**", login)

    executavel = CHROMIUM_CONTEINER if Path(CHROMIUM_CONTEINER).exists() else None
    argumentos = argumentos_chromium(executavel)
    return PerfilNavegador(
        pasta / "browser-profile",
        executavel=executavel,
        argumentos=argumentos,
        preparar_contexto=preparar,
    )


def _rotas_padrao() -> dict[str, str | None]:
    return {
        "/mail/inbox": _ler("outlook_inbox.html"),
        "/mail/sentitems": _ler("outlook_sent.html"),
        "/mail/id/AAMkAD001": _ler("outlook_message.html"),
    }


def test_url_do_outlook_aceita_so_o_host_do_outlook() -> None:
    assert url_do_outlook("/mail/id/1") == "https://outlook.office.com/mail/id/1"
    assert url_do_outlook("https://outlook.office.com/mail/inbox") is not None
    assert url_do_outlook("https://outlook.office.com.evil.test/x") is None
    assert url_do_outlook("http://outlook.office.com/x") is None
    assert url_do_outlook("javascript:alert(1)") is None
    assert url_do_outlook(None) is None


@pytest.mark.asyncio
async def test_lista_emails_de_todas_as_pastas(tmp_path: Path) -> None:
    conector = OutlookWebConnector(_perfil(tmp_path, _rotas_padrao()))
    emails = await conector.listar_emails()

    por_pasta = {(e.pasta, e.assunto) for e in emails}
    assert ("Caixa de Entrada", "Reunião de terça") in por_pasta
    assert ("Caixa de Entrada", "Boletim semanal") in por_pasta
    assert ("Itens Enviados", "Confirmação do envio") in por_pasta

    reuniao = next(e for e in emails if e.assunto == "Reunião de terça")
    assert reuniao.remetente == "Ana Exemplo"
    assert reuniao.lido is False
    assert reuniao.previa == "Oi, podemos conversar amanhã cedo?"
    assert reuniao.id == "AAMkAD001"
    assert reuniao.url == "https://outlook.office.com/mail/id/AAMkAD001"

    boletim = next(e for e in emails if e.assunto == "Boletim semanal")
    assert boletim.lido is True


@pytest.mark.asyncio
async def test_respeita_limite_por_pasta(tmp_path: Path) -> None:
    conector = OutlookWebConnector(_perfil(tmp_path, _rotas_padrao()), limite_por_pasta=1)
    emails = await conector.listar_emails()
    assert sum(1 for e in emails if e.pasta == "Caixa de Entrada") == 1


@pytest.mark.asyncio
async def test_sessao_expirada_no_meio_da_leitura_pede_login(tmp_path: Path) -> None:
    rotas = _rotas_padrao()
    rotas["/mail/sentitems"] = None  # a Microsoft mandou para o login na segunda pasta
    conector = OutlookWebConnector(_perfil(tmp_path, rotas))
    with pytest.raises(LoginRequiredError):
        await conector.listar_emails()


@pytest.mark.asyncio
async def test_pagina_sem_lista_vira_page_changed(tmp_path: Path) -> None:
    rotas = _rotas_padrao()
    rotas["/mail/sentitems"] = "<html><body><nav role='tree'>só menu</nav></body></html>"
    conector = OutlookWebConnector(_perfil(tmp_path, rotas), tempo_limite_ms=1_500)
    with pytest.raises(PageChangedError):
        await conector.listar_emails()


@pytest.mark.asyncio
async def test_sem_pastas_vira_page_changed(tmp_path: Path) -> None:
    rotas = {"/mail/inbox": "<html><body><main>sem menu</main></body></html>"}
    conector = OutlookWebConnector(_perfil(tmp_path, rotas), tempo_limite_ms=1_500)
    with pytest.raises(PageChangedError, match="pastas"):
        await conector.listar_emails()


@pytest.mark.asyncio
async def test_abre_email_e_le_o_corpo(tmp_path: Path) -> None:
    conector = OutlookWebConnector(_perfil(tmp_path, _rotas_padrao()))
    completo = await conector.abrir_email("AAMkAD001")
    assert completo.remetente == "Ana Exemplo"
    assert completo.assunto == "Reunião de terça"
    assert "podemos conversar amanhã cedo" in completo.corpo


def test_sync_gera_documentos_somente_leitura(tmp_path: Path) -> None:
    conector = OutlookWebConnector(_perfil(tmp_path, _rotas_padrao()))
    documentos = list(conector.sync())
    assert len(documentos) == 3
    doc = next(d for d in documentos if d.title == "Reunião de terça")
    assert doc.doc_id == "outlook_web:AAMkAD001"
    assert doc.source == "outlook_web"
    assert doc.doc_type == "email"
    assert doc.metadata["pasta"] == "Caixa de Entrada"
    assert doc.metadata["lido"] is False


def test_is_connected_depende_do_perfil(tmp_path: Path) -> None:
    perfil = _perfil(tmp_path, {})
    conector = OutlookWebConnector(perfil)
    assert conector.is_connected() is False
    perfil.pasta.mkdir(parents=True)
    (perfil.pasta / "Preferences").write_text("{}", encoding="utf-8")
    assert conector.is_connected() is True
    conector.disconnect()
    assert (perfil.pasta / "Preferences").exists()


def test_sync_status_e_ocioso() -> None:
    assert OutlookWebConnector.connector_id == "outlook_web"
    assert OutlookWebConnector(_perfil(Path("."), {})).sync_status().state == "idle"
