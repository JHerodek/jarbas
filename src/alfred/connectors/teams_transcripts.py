"""Transcrições de reuniões encerradas do Teams Web: baixa o .vtt para a pasta de dados.

Procura a reunião pelo título e pela data na lista de reuniões (escolha do usuário).
Sem transcrição, devolve `sem_transcricao` e segue sem erro. Somente leitura: não
altera a reunião, não compartilha o arquivo e não envia nada.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from playwright.async_api import Page
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from alfred.browser import PerfilNavegador, garantir_sessao
from alfred.browser.errors import PageChangedError
from alfred.browser.selectors import teams as sel
from alfred.config import pasta_dados
from alfred.connectors.teams_web import url_do_teams
from alfred.text.vtt import ErroVtt, parse_vtt

STATUS_BAIXADA = "baixada"
STATUS_SEM_TRANSCRICAO = "sem_transcricao"
TEMPO_LIMITE_MS = 15_000


@dataclass(frozen=True)
class ResultadoTranscricao:
    status: str
    caminho: Path | None = None


def nome_do_arquivo(titulo: str, dia: date) -> str:
    """Nome seguro: sem separadores de pasta nem caracteres estranhos."""
    base = re.sub(r"[^\w\-]+", "_", titulo, flags=re.UNICODE).strip("_")[:80] or "reuniao"
    return f"{base}_{dia.isoformat()}.vtt"


class TeamsTranscriptsConnector:
    """Baixa transcrições de reuniões do Teams Web com o perfil do Alfred."""

    def __init__(
        self,
        perfil: PerfilNavegador,
        *,
        pasta_destino: Path | None = None,
        tempo_limite_ms: int = TEMPO_LIMITE_MS,
    ) -> None:
        self._perfil = perfil
        self._pasta_destino = pasta_destino or pasta_dados() / "transcricoes"
        self._tempo_limite_ms = tempo_limite_ms

    async def transcricao_da_reuniao(self, titulo: str, dia: date) -> ResultadoTranscricao:
        """Baixa o .vtt da reunião `titulo` em `dia`, ou devolve `sem_transcricao`."""
        async with self._perfil.pagina_logada(
            sel.URL_REUNIOES, tempo_limite_ms=self._tempo_limite_ms
        ) as pagina:
            recap = await self._achar_recap(pagina, titulo, dia)
            if recap is None:
                return ResultadoTranscricao(STATUS_SEM_TRANSCRICAO)
            await pagina.goto(recap, timeout=self._tempo_limite_ms)
            await garantir_sessao(pagina)
            vtt = await self._url_do_vtt(pagina)
            if vtt is None:
                return ResultadoTranscricao(STATUS_SEM_TRANSCRICAO)
            conteudo = await self._baixar_texto(pagina, vtt)

        try:
            parse_vtt(conteudo)
        except ErroVtt as erro:
            raise PageChangedError("A transcrição baixada não está no formato esperado.") from erro
        self._pasta_destino.mkdir(parents=True, exist_ok=True)
        caminho = self._pasta_destino / nome_do_arquivo(titulo, dia)
        caminho.write_text(conteudo, encoding="utf-8")
        return ResultadoTranscricao(STATUS_BAIXADA, caminho)

    async def _achar_recap(self, pagina: Page, titulo: str, dia: date) -> str | None:
        try:
            await pagina.wait_for_selector(sel.LISTA_REUNIOES, timeout=self._tempo_limite_ms)
        except PlaywrightTimeoutError as erro:
            raise PageChangedError("Não encontrei a lista de reuniões do Teams.") from erro
        itens = pagina.locator(sel.ITEM_REUNIAO)
        for i in range(await itens.count()):
            item = itens.nth(i)
            if (await item.get_attribute("data-data")) != dia.isoformat():
                continue
            titulo_item = await item.locator(sel.CAMPO_TITULO_REUNIAO).first.inner_text()
            if titulo_item.strip() != titulo.strip():
                continue
            link = item.locator(sel.LINK_RECAP)
            if await link.count() == 0:
                continue  # outra reunião com o mesmo título e dia pode ter o recap
            return url_do_teams(await link.first.get_attribute("href"))
        return None

    async def _url_do_vtt(self, pagina: Page) -> str | None:
        botao = pagina.locator(sel.BOTAO_TRANSCRICAO)
        if await botao.count() > 0:
            await botao.first.click()
        link = pagina.locator(sel.LINK_VTT)
        if await link.count() == 0:
            return None
        return url_do_teams(await link.first.get_attribute("href"))

    async def _baixar_texto(self, pagina: Page, url: str) -> str:
        """Busca o arquivo pelo próprio navegador, com a sessão do perfil."""
        resposta: Any = await pagina.evaluate(
            "async (u) => (await fetch(u, { credentials: 'include' })).text()",
            url,
        )
        return str(resposta)
