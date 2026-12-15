"""Conector Teams Web: chats com mensagens novas e mensagens recentes, somente leitura.

Usa o perfil de navegador do Alfred (F3-T01). Nunca envia, edita nem marca mensagens.
Um chat é "com novidade" quando a página o marca com `data-nao-lida="true"`.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urljoin, urlsplit

from openjarvis.connectors._stubs import BaseConnector, Document, SyncStatus
from playwright.async_api import Locator, Page
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from alfred.browser import PerfilNavegador, garantir_sessao
from alfred.browser.errors import PageChangedError
from alfred.browser.selectors import teams as sel
from alfred.config import pasta_dados
from alfred.connectors.outlook_web import executar_sincrono, texto_de

CONNECTOR_ID = "teams_web"
TEMPO_LISTA_MS = 15_000
LIMITE_CHATS = 20
LIMITE_MENSAGENS = 30


@dataclass(frozen=True)
class ResumoChat:
    id: str
    nome: str
    previa: str
    hora: str
    nao_lida: bool
    url: str


@dataclass(frozen=True)
class MensagemTeams:
    autor: str
    hora: str
    texto: str
    id: str = ""


def id_sintetico(autor: str, hora: str, texto: str) -> str:
    """Identificador estável para a mensagem que a página não identifica.

    Sem id o ponto de leitura nunca avança e o mesmo trecho seria resumido de novo a cada
    pedido. Vem do conteúdo (autor, hora e texto), então muda se a mensagem for editada.
    """
    resumo = hashlib.sha256("\x1f".join((autor, hora, texto)).encode()).hexdigest()
    return f"h:{resumo[:16]}"


def url_do_teams(href: str | None) -> str | None:
    """Devolve a URL absoluta se ela aponta para o Teams Web por HTTPS; senão, `None`."""
    if not href:
        return None
    absoluta = urljoin(sel.URL_TEAMS + "/", href)
    partes = urlsplit(absoluta)
    if partes.scheme != "https" or (partes.hostname or "").lower() != sel.HOST_TEAMS:
        return None
    return absoluta


# OpenJarvis não tem tipos para o pacote: a herança de Any é esperada (ver rules/code-style.md).
class TeamsWebConnector(BaseConnector):  # type: ignore[misc]
    """Lê chats e mensagens do Teams Web com o perfil de navegador do Alfred."""

    connector_id = CONNECTOR_ID
    display_name = "Teams Web"
    auth_type = "local"

    def __init__(
        self,
        perfil: PerfilNavegador | None = None,
        *,
        limite_chats: int = LIMITE_CHATS,
        limite_mensagens: int = LIMITE_MENSAGENS,
        tempo_limite_ms: int = TEMPO_LISTA_MS,
    ) -> None:
        self._perfil = perfil or PerfilNavegador(pasta_dados() / "browser-profile")
        self._limite_chats = limite_chats
        self._limite_mensagens = limite_mensagens
        self._tempo_limite_ms = tempo_limite_ms

    def is_connected(self) -> bool:
        pasta = self._perfil.pasta
        return pasta.is_dir() and any(pasta.iterdir())

    def disconnect(self) -> None:
        """Não apaga o perfil: as sessões são dados do usuário."""

    def sync(
        self, *, since: datetime | None = None, cursor: str | None = None
    ) -> Iterator[Document]:
        """Gera um `Document` por chat com novidade. `since` e `cursor` não são usados."""
        for chat in executar_sincrono(self.listar_chats_com_novidades()):
            yield Document(
                doc_id=f"{CONNECTOR_ID}:{chat.id}",
                source=CONNECTOR_ID,
                doc_type="chat",
                content=chat.previa,
                title=chat.nome,
                url=chat.url,
                metadata={"hora": chat.hora, "nao_lida": chat.nao_lida},
            )

    def sync_status(self) -> SyncStatus:
        return SyncStatus(state="idle")

    async def listar_chats_com_novidades(self) -> list[ResumoChat]:
        """Chats marcados com novidade, até o limite. Não abre nenhum chat."""
        async with self._perfil.pagina_logada(
            sel.URL_CHATS, tempo_limite_ms=self._tempo_limite_ms
        ) as pagina:
            await self._esperar_lista(pagina)
            itens = pagina.locator(sel.ITEM_CHAT)
            resultado: list[ResumoChat] = []
            for i in range(await itens.count()):
                chat = await self._ler_chat(itens.nth(i))
                if chat is not None and chat.nao_lida:
                    resultado.append(chat)
                if len(resultado) >= self._limite_chats:
                    break
            return resultado

    async def ler_mensagens(self, chat_id: str) -> list[MensagemTeams]:
        """Mensagens recentes de um chat, em ordem de chegada. Só leitura."""
        async with self._perfil.pagina_logada(
            sel.URL_CHATS, tempo_limite_ms=self._tempo_limite_ms
        ) as pagina:
            await self._esperar_lista(pagina)
            item = pagina.locator(f"{sel.LISTA_CHATS} [role='option'][data-chat-id='{chat_id}']")
            if await item.count() == 0:
                raise PageChangedError("Não encontrei esse chat no Teams.")
            url = url_do_teams(await item.first.get_attribute("href"))
            if url is None:
                raise PageChangedError("O chat não tem um endereço válido.")
            await pagina.goto(url, timeout=self._tempo_limite_ms)
            await garantir_sessao(pagina)
            await self._esperar_mensagens(pagina)
            return await self._ler_mensagens(pagina.locator(sel.ITEM_MENSAGEM))

    async def _ler_chat(self, item: Locator) -> ResumoChat | None:
        chat_id = await item.get_attribute("data-chat-id")
        url = url_do_teams(await item.get_attribute("href"))
        if not chat_id or url is None:
            return None
        return ResumoChat(
            id=chat_id,
            nome=await texto_de(item, sel.CAMPO_NOME_CHAT),
            previa=await texto_de(item, sel.CAMPO_PREVIA_CHAT),
            hora=await texto_de(item, sel.CAMPO_HORA_CHAT),
            nao_lida=(await item.get_attribute("data-nao-lida")) == "true",
            url=url,
        )

    async def _ler_mensagens(self, itens: Locator) -> list[MensagemTeams]:
        mensagens: list[MensagemTeams] = []
        total = await itens.count()
        # A página lista da mais antiga para a mais nova: o limite guarda as mais recentes.
        for i in range(max(0, total - self._limite_mensagens), total):
            item = itens.nth(i)
            autor = await texto_de(item, sel.CAMPO_AUTOR)
            hora = await texto_de(item, sel.CAMPO_HORA_MENSAGEM)
            texto = await texto_de(item, sel.CAMPO_TEXTO_MENSAGEM)
            mensagens.append(
                MensagemTeams(
                    id=(await item.get_attribute("data-mensagem-id"))
                    or id_sintetico(autor, hora, texto),
                    autor=autor,
                    hora=hora,
                    texto=texto,
                )
            )
        return mensagens

    async def _esperar_lista(self, pagina: Page) -> None:
        try:
            await pagina.wait_for_selector(sel.LISTA_CHATS, timeout=self._tempo_limite_ms)
        except PlaywrightTimeoutError as erro:
            raise PageChangedError("Não encontrei a lista de chats do Teams.") from erro

    async def _esperar_mensagens(self, pagina: Page) -> None:
        try:
            await pagina.wait_for_selector(sel.LISTA_MENSAGENS, timeout=self._tempo_limite_ms)
        except PlaywrightTimeoutError as erro:
            raise PageChangedError("Não encontrei as mensagens do chat.") from erro
