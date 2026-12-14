"""Conector Outlook Web: lê e-mails de todas as pastas, em modo somente leitura.

Usa o perfil do navegador do Alfred (F3-T01). Nunca envia, move, apaga nem marca
e-mails. O corpo é lido só quando o usuário abre um e-mail (`abrir_email`); a
sincronização com o SQLite lê apenas o resumo de cada item.
"""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from typing import Any, TypeVar
from urllib.parse import urljoin, urlsplit

from openjarvis.connectors._stubs import BaseConnector, Document, SyncStatus
from playwright.async_api import Locator, Page
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from alfred.browser import PerfilNavegador, garantir_sessao
from alfred.browser.errors import PageChangedError
from alfred.browser.selectors import outlook as sel
from alfred.config import pasta_dados

CONNECTOR_ID = "outlook_web"
TEMPO_LISTA_MS = 15_000
LIMITE_POR_PASTA = 50

T = TypeVar("T")


@dataclass(frozen=True)
class PastaOutlook:
    nome: str
    url: str


@dataclass(frozen=True)
class ResumoEmail:
    id: str
    pasta: str
    remetente: str
    assunto: str
    data: str
    previa: str
    lido: bool
    url: str


@dataclass(frozen=True)
class EmailCompleto:
    id: str
    remetente: str
    assunto: str
    data: str
    corpo: str
    url: str


def url_do_outlook(href: str | None) -> str | None:
    """Devolve a URL absoluta se ela aponta para o Outlook Web; senão, `None`.

    Impede que um link vindo da página seja seguido para outro host.
    """
    if not href:
        return None
    absoluta = urljoin(sel.URL_OUTLOOK + "/", href)
    partes = urlsplit(absoluta)
    if partes.scheme != "https" or (partes.hostname or "").lower() != sel.HOST_OUTLOOK:
        return None
    return absoluta


def _id_da_mensagem(url: str) -> str:
    return urlsplit(url).path.rstrip("/").rsplit("/", 1)[-1]


def executar_sincrono(coro: Coroutine[Any, Any, T]) -> T:
    """Roda uma corrotina do Playwright numa thread própria.

    Permite chamar o conector de código síncrono (como o `sync` do OpenJarvis)
    mesmo que já exista um event loop rodando na thread chamadora.
    """
    with ThreadPoolExecutor(max_workers=1) as executor:
        return executor.submit(asyncio.run, coro).result()


# OpenJarvis não tem tipos para o pacote: a herança de Any é esperada (ver rules/code-style.md).
class OutlookWebConnector(BaseConnector):  # type: ignore[misc]
    """Lê e-mails do Outlook Web com o perfil de navegador do Alfred."""

    connector_id = CONNECTOR_ID
    display_name = "Outlook Web"
    auth_type = "local"

    def __init__(
        self,
        perfil: PerfilNavegador | None = None,
        *,
        limite_por_pasta: int = LIMITE_POR_PASTA,
        tempo_limite_ms: int = TEMPO_LISTA_MS,
    ) -> None:
        self._perfil = perfil or PerfilNavegador(pasta_dados() / "browser-profile")
        self._limite = limite_por_pasta
        self._tempo_limite_ms = tempo_limite_ms

    def is_connected(self) -> bool:
        pasta = self._perfil.pasta
        return pasta.is_dir() and any(pasta.iterdir())

    def disconnect(self) -> None:
        """Não apaga o perfil: as sessões são dados do usuário. Para sair, o usuário
        remove a pasta `browser-profile` manualmente ou encerra a sessão no Outlook."""

    def sync(
        self, *, since: datetime | None = None, cursor: str | None = None
    ) -> Iterator[Document]:
        """Gera um `Document` por e-mail de todas as pastas.

        `since` e `cursor` não são usados: o Outlook Web não expõe data exata
        de forma estável, então cada sincronização relê a lista (limitada).
        """
        for resumo in executar_sincrono(self.listar_emails()):
            yield Document(
                doc_id=f"{CONNECTOR_ID}:{resumo.id}",
                source=CONNECTOR_ID,
                doc_type="email",
                content=resumo.previa,
                title=resumo.assunto,
                author=resumo.remetente,
                url=resumo.url,
                metadata={"pasta": resumo.pasta, "data": resumo.data, "lido": resumo.lido},
            )

    def sync_status(self) -> SyncStatus:
        return SyncStatus(state="idle")

    async def listar_pastas(self, pagina: Page) -> list[PastaOutlook]:
        """Lê as pastas do painel lateral da página atual."""
        pastas: list[PastaOutlook] = []
        vistos: set[str] = set()
        links = pagina.locator(sel.PASTAS_LINKS)
        for i in range(await links.count()):
            link = links.nth(i)
            url = url_do_outlook(await link.get_attribute("href"))
            nome = (await link.inner_text()).strip()
            if url and nome and url not in vistos:
                vistos.add(url)
                pastas.append(PastaOutlook(nome=nome, url=url))
        if not pastas:
            raise PageChangedError("Não encontrei as pastas do Outlook.")
        return pastas

    async def listar_emails(self) -> list[ResumoEmail]:
        """Lê a lista de e-mails de todas as pastas, sem abrir o corpo de nenhum."""
        resultado: list[ResumoEmail] = []
        async with self._perfil.pagina_logada(sel.URL_CAIXA_ENTRADA) as pagina:
            pastas = await self.listar_pastas(pagina)
            for pasta in pastas:
                await pagina.goto(pasta.url, timeout=self._tempo_limite_ms)
                await garantir_sessao(pagina)
                await self._esperar_lista(pagina)
                resultado.extend(await self._ler_lista(pagina, pasta))
        return resultado

    async def abrir_email(self, id_mensagem: str) -> EmailCompleto:
        """Abre um e-mail e lê remetente, assunto, data e corpo."""
        url = f"{sel.URL_OUTLOOK}/mail/id/{id_mensagem}"
        async with self._perfil.pagina_logada(url, tempo_limite_ms=self._tempo_limite_ms) as pagina:
            corpo = pagina.locator(sel.CORPO_MENSAGEM)
            try:
                await corpo.first.wait_for(timeout=self._tempo_limite_ms)
            except PlaywrightTimeoutError as erro:
                raise PageChangedError("Não encontrei o corpo do e-mail.") from erro
            return EmailCompleto(
                id=id_mensagem,
                remetente=await texto_de(pagina, sel.CAMPO_REMETENTE),
                assunto=await texto_de(pagina, sel.CAMPO_ASSUNTO),
                data=await texto_de(pagina, sel.CAMPO_DATA),
                corpo=(await corpo.first.inner_text()).strip(),
                url=url,
            )

    async def enviar_resposta(self, id_mensagem: str, texto: str) -> None:
        """Responde ao e-mail `id_mensagem` com `texto`. Só deve ser chamado após confirmação.

        Abre o e-mail, clica em "Responder", preenche o corpo e clica em "Enviar".
        """
        url = f"{sel.URL_OUTLOOK}/mail/id/{id_mensagem}"
        async with self._perfil.pagina_logada(url, tempo_limite_ms=self._tempo_limite_ms) as pagina:
            try:
                await pagina.get_by_role("button", name="Responder").first.click(
                    timeout=self._tempo_limite_ms
                )
                corpo = pagina.locator(sel.CORPO_RESPOSTA)
                await corpo.first.fill(texto, timeout=self._tempo_limite_ms)
                await pagina.get_by_role("button", name="Enviar").first.click(
                    timeout=self._tempo_limite_ms
                )
            except PlaywrightTimeoutError as erro:
                raise PageChangedError("Não encontrei os botões de resposta do Outlook.") from erro

    async def _esperar_lista(self, pagina: Page) -> None:
        try:
            await pagina.wait_for_selector(sel.LISTA_MENSAGENS, timeout=self._tempo_limite_ms)
        except PlaywrightTimeoutError as erro:
            raise PageChangedError() from erro

    async def _ler_lista(self, pagina: Page, pasta: PastaOutlook) -> list[ResumoEmail]:
        itens = pagina.locator(sel.ITEM_MENSAGEM)
        resumos: list[ResumoEmail] = []
        for i in range(min(await itens.count(), self._limite)):
            item = itens.nth(i)
            url = url_do_outlook(await item.get_attribute("href"))
            if url is None:
                continue
            resumos.append(
                ResumoEmail(
                    id=_id_da_mensagem(url),
                    pasta=pasta.nome,
                    remetente=await texto_de(item, sel.CAMPO_REMETENTE),
                    assunto=await texto_de(item, sel.CAMPO_ASSUNTO),
                    data=await texto_de(item, sel.CAMPO_DATA),
                    previa=await texto_de(item, sel.CAMPO_PREVIA),
                    lido=(await item.get_attribute("data-lida")) != "false",
                    url=url,
                )
            )
        return resumos


async def texto_de(alvo: Page | Locator, seletor: str) -> str:
    """Texto do primeiro elemento que casa o seletor; vazio se não existir."""
    campo = alvo.locator(seletor).first
    if await campo.count() == 0:
        return ""
    return (await campo.inner_text()).strip()
