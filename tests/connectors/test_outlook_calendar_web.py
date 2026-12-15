"""Testes da agenda do Outlook Web com páginas sintéticas (sem rede, sem conta real)."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import pytest
from playwright.async_api import BrowserContext, Route

from alfred.browser import LoginRequiredError, PerfilNavegador
from alfred.browser.errors import PageChangedError
from alfred.connectors.outlook_calendar_web import OutlookCalendarWebConnector, link_seguro
from chromium_teste import argumentos as argumentos_chromium

CHROMIUM_CONTEINER = "/opt/pw-browsers/chromium-1243/chrome-linux64/chrome"
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "pages"
LOGIN = "https://login.microsoftonline.com/common/oauth2/authorize"
HOJE = date(2026, 12, 14)


def _ler(nome: str) -> str:
    return (FIXTURES / nome).read_text(encoding="utf-8")


def _perfil(pasta: Path, rotas: dict[str, str | None]) -> PerfilNavegador:
    """Páginas do Outlook servidas pelo dicionário; `None` simula sessão expirada."""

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
        "/calendar/view/week": _ler("outlook_calendar.html"),
        "/calendar/view/week/proxima": _ler("outlook_calendar_proxima.html"),
    }


def test_link_seguro_aceita_so_https() -> None:
    assert link_seguro("https://teams.example.test/l/x") == "https://teams.example.test/l/x"
    assert link_seguro("javascript:alert(1)") is None
    assert link_seguro("http://insegura.test/") is None
    assert link_seguro(None) is None


@pytest.mark.asyncio
async def test_lista_hoje_e_proximos_7_dias_em_ordem(tmp_path: Path) -> None:
    conector = OutlookCalendarWebConnector(_perfil(tmp_path, _rotas_padrao()))
    eventos = await conector.listar_eventos(HOJE)

    assert [e.titulo for e in eventos] == [
        "Daily da equipe",
        "Revisão do orçamento",
        "Almoço de integração",
    ]
    daily = eventos[0]
    assert daily.inicio == datetime(2026, 12, 14, 9, 0)
    assert daily.fim == datetime(2026, 12, 14, 9, 30)
    assert daily.local == "Teams"
    assert daily.organizador == "Ana Exemplo"
    assert daily.link == "https://teams.example.test/l/meetup-join/EXEMPLO"


@pytest.mark.asyncio
async def test_exclui_evento_no_oitavo_dia_e_link_inseguro(tmp_path: Path) -> None:
    conector = OutlookCalendarWebConnector(_perfil(tmp_path, _rotas_padrao()))
    eventos = await conector.listar_eventos(HOJE)

    titulos = {e.titulo for e in eventos}
    assert "Fora da janela" not in titulos  # 21/12 é o 8.º dia, fora de [14/12, 21/12)
    almoco = next(e for e in eventos if e.titulo == "Almoço de integração")
    assert almoco.link is None  # javascript: nunca é aceito
    assert almoco.local == ""


@pytest.mark.asyncio
async def test_sessao_expirada_na_semana_seguinte_pede_login(tmp_path: Path) -> None:
    rotas = _rotas_padrao()
    rotas["/calendar/view/week/proxima"] = None
    conector = OutlookCalendarWebConnector(_perfil(tmp_path, rotas))
    with pytest.raises(LoginRequiredError):
        await conector.listar_eventos(HOJE)


@pytest.mark.asyncio
async def test_agenda_ausente_vira_page_changed(tmp_path: Path) -> None:
    rotas = {"/calendar/view/week": "<html><body>sem agenda</body></html>"}
    conector = OutlookCalendarWebConnector(_perfil(tmp_path, rotas), tempo_limite_ms=1_500)
    with pytest.raises(PageChangedError):
        await conector.listar_eventos(HOJE)


@pytest.mark.asyncio
async def test_sem_botao_proxima_semana_vira_page_changed(tmp_path: Path) -> None:
    rotas = _rotas_padrao()
    rotas["/calendar/view/week"] = rotas["/calendar/view/week"].replace(
        'aria-label="Próxima semana"', 'aria-label="Outra coisa"'
    )
    conector = OutlookCalendarWebConnector(_perfil(tmp_path, rotas), tempo_limite_ms=1_500)
    with pytest.raises(PageChangedError, match="Próxima semana"):
        await conector.listar_eventos(HOJE)


@pytest.mark.asyncio
async def test_eventos_sem_id_no_mesmo_horario_ficam_os_dois(tmp_path: Path) -> None:
    semana = _ler("outlook_calendar.html").replace(' data-id="EVT001"', "")
    semana = semana.replace(
        '<div role="option" data-id="EVT002" data-inicio="2026-12-17T14:00"',
        '<div role="option" data-inicio="2026-12-14T09:00"',
    )
    rotas = {**_rotas_padrao(), "/calendar/view/week": semana}
    conector = OutlookCalendarWebConnector(_perfil(tmp_path, rotas))

    eventos = await conector.listar_eventos(HOJE)

    titulos = [e.titulo for e in eventos if e.inicio == datetime(2026, 12, 14, 9, 0)]
    assert sorted(titulos) == ["Daily da equipe", "Revisão do orçamento"]
