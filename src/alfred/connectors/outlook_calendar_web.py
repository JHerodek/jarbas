"""Conector de agenda do Outlook Web: eventos de hoje e dos próximos 7 dias, somente leitura.

Lê a visão Semana atual e, com um clique em "Próxima semana", a seguinte. Depois
filtra pela janela [hoje, hoje + 7 dias). Não cria, altera nem recusa convites.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from urllib.parse import urlsplit

from playwright.async_api import Locator, Page
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from alfred.browser import PerfilNavegador, garantir_sessao
from alfred.browser.errors import PageChangedError
from alfred.browser.selectors import outlook as sel
from alfred.connectors.outlook_web import TEMPO_LISTA_MS, texto_de

DIAS_JANELA = 7


@dataclass(frozen=True)
class EventoAgenda:
    id: str
    titulo: str
    inicio: datetime
    fim: datetime | None
    local: str
    link: str | None
    organizador: str


def link_seguro(href: str | None) -> str | None:
    """Aceita só links HTTPS. Nunca são seguidos: são apenas exibidos ao usuário."""
    if not href:
        return None
    partes = urlsplit(href)
    if partes.scheme != "https" or not partes.hostname:
        return None
    return href


async def _link_do_evento(item: Locator) -> str | None:
    ancoras = item.locator("a[href]")
    if await ancoras.count() == 0:
        return None
    return link_seguro(await ancoras.first.get_attribute("href"))


def _data_iso(valor: str | None, campo: str) -> datetime | None:
    if not valor:
        return None
    try:
        return datetime.fromisoformat(valor)
    except ValueError as erro:
        raise PageChangedError(f"Data do evento fora do formato esperado ({campo}).") from erro


class OutlookCalendarWebConnector:
    """Lê eventos da agenda do Outlook Web com o perfil de navegador do Alfred."""

    connector_id = "outlook_calendar_web"

    def __init__(self, perfil: PerfilNavegador, *, tempo_limite_ms: int = TEMPO_LISTA_MS) -> None:
        self._perfil = perfil
        self._tempo_limite_ms = tempo_limite_ms

    async def listar_eventos(self, hoje: date | None = None) -> list[EventoAgenda]:
        """Eventos de `hoje` até `hoje + 7 dias` (sem o 8.º dia), em ordem de início."""
        inicio_janela = hoje or date.today()
        fim_janela = inicio_janela + timedelta(days=DIAS_JANELA)
        eventos: dict[str, EventoAgenda] = {}
        async with self._perfil.pagina_logada(
            sel.URL_CALENDARIO, tempo_limite_ms=self._tempo_limite_ms
        ) as pagina:
            for lido in (await self._ler_semana(pagina), await self._ler_proxima(pagina)):
                for evento in lido:
                    eventos.setdefault(evento.id, evento)
        return sorted(
            (e for e in eventos.values() if inicio_janela <= e.inicio.date() < fim_janela),
            key=lambda e: e.inicio,
        )

    async def _ler_semana(self, pagina: Page) -> list[EventoAgenda]:
        await self._esperar_agenda(pagina)
        return await self._ler_itens(pagina.locator(sel.AGENDA_ITENS))

    async def _ler_proxima(self, pagina: Page) -> list[EventoAgenda]:
        botao = pagina.locator(sel.BOTAO_PROXIMA_SEMANA)
        if await botao.count() == 0:
            raise PageChangedError("Não encontrei o botão Próxima semana.")
        await botao.first.click()
        await garantir_sessao(pagina)
        await self._esperar_agenda(pagina)
        return await self._ler_itens(pagina.locator(sel.AGENDA_ITENS))

    async def _esperar_agenda(self, pagina: Page) -> None:
        try:
            await pagina.wait_for_selector(sel.GRADE_AGENDA, timeout=self._tempo_limite_ms)
        except PlaywrightTimeoutError as erro:
            raise PageChangedError("Não encontrei a agenda do Outlook.") from erro

    async def _ler_itens(self, itens: Locator) -> list[EventoAgenda]:
        eventos: list[EventoAgenda] = []
        for i in range(await itens.count()):
            item = itens.nth(i)
            inicio = _data_iso(await item.get_attribute("data-inicio"), "início")
            if inicio is None:
                raise PageChangedError("Evento sem data de início.")
            fim = _data_iso(await item.get_attribute("data-fim"), "fim")
            titulo = await texto_de(item, sel.CAMPO_TITULO)
            # Sem `data-id`, o início sozinho fundiria compromissos simultâneos.
            id_evento = (await item.get_attribute("data-id")) or f"{inicio.isoformat()}|{titulo}"
            eventos.append(
                EventoAgenda(
                    id=id_evento,
                    titulo=titulo,
                    inicio=inicio,
                    fim=fim,
                    local=await texto_de(item, sel.CAMPO_LOCAL),
                    link=await _link_do_evento(item),
                    organizador=await texto_de(item, sel.CAMPO_ORGANIZADOR),
                )
            )
        return eventos
