"""Agendador do app (F7-T05): uma thread que a cada 60 s roda as automações vencidas.

As funções registradas são só de leitura. O briefing junta as fontes de leitura cuja integração
está ligada na hora de rodar; uma fonte que falha vira aviso, e as outras seguem. Ferramenta
externa nunca vira função de automação: confirmação na tela é regra inviolável.
"""

from __future__ import annotations

import logging
import sqlite3
import threading
from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any

from alfred.automations import scheduler
from alfred.automations.daily_briefing import (
    FUNCAO_BRIEFING,
    criar_funcao_briefing,
    garantir_automacao_padrao,
)
from alfred.tools.catalogo import criar_catalogo
from alfred.tools.comum import INTEGRACAO_EMAIL, INTEGRACAO_TEAMS, INTEGRACAO_WHATSAPP
from alfred.tools.registry import Ferramenta

INTERVALO_SEGUNDOS = 60
TEXTO_SEM_FONTES = (
    "Nenhuma fonte de leitura está ligada. Ligue em Configurações para ver o briefing."
)
# (título da seção, nome da ferramenta de leitura, integração que precisa estar ligada)
FONTES_DO_BRIEFING = (
    ("E-mails não lidos", "resumir_emails", INTEGRACAO_EMAIL),
    ("Agenda de hoje", "agenda_do_dia", INTEGRACAO_EMAIL),
    ("Teams", "resumir_teams", INTEGRACAO_TEAMS),
    ("WhatsApp", "resumir_whatsapp", INTEGRACAO_WHATSAPP),
)

_log = logging.getLogger(__name__)


def _sem_envelope(texto: str) -> str:
    """Tira o bloco `<dados>` que as ferramentas de leitura põem em volta do texto."""
    linhas = texto.strip().splitlines()
    if len(linhas) >= 2 and linhas[0] == "<dados>" and linhas[-1] == "</dados>":
        return "\n".join(linhas[1:-1])
    return texto


def _fonte(ferramenta: Ferramenta) -> Callable[[], str]:
    def buscar() -> str:
        return _sem_envelope(ferramenta.executor({}))

    return buscar


def funcoes_do_agendador(servicos: Any) -> dict[str, Callable[[], str]]:
    """Funções que as automações podem rodar. Hoje, só o briefing."""

    def briefing() -> str:
        catalogo = criar_catalogo(servicos)
        ligadas = [
            (titulo, _fonte(catalogo[nome]))
            for titulo, nome, integracao in FONTES_DO_BRIEFING
            if servicos.integracao_ligada(integracao)
        ]
        if not ligadas:
            return TEXTO_SEM_FONTES
        return criar_funcao_briefing(ligadas)()

    return {FUNCAO_BRIEFING: briefing}


def rodar_uma_vez(
    abrir_banco: Callable[[], sqlite3.Connection],
    funcoes: Mapping[str, Callable[[], str]],
    agora: datetime,
) -> dict[str, str]:
    """Roda as automações vencidas uma vez. Quem chama não precisa de conexão própria."""
    conexao = abrir_banco()
    try:
        return scheduler.executar_vencidas(conexao, funcoes, agora)
    finally:
        conexao.close()


def iniciar_agendador(
    abrir_banco: Callable[[], sqlite3.Connection],
    funcoes: Mapping[str, Callable[[], str]],
    *,
    relogio: Callable[[], datetime] = datetime.now,
    intervalo: float = INTERVALO_SEGUNDOS,
) -> threading.Event:
    """Sobe a thread do agendador. Devolve o evento que, quando marcado, para a thread."""
    parar = threading.Event()

    def laco() -> None:
        while not parar.wait(intervalo):
            try:
                rodar_uma_vez(abrir_banco, funcoes, relogio())
            except Exception as erro:
                # Só o tipo do erro: a mensagem pode trazer conteúdo de e-mail ou de chat.
                _log.warning("Falha ao rodar as automações: %s", type(erro).__name__)

    threading.Thread(target=laco, name="agendador-alfred", daemon=True).start()
    return parar


def preparar_automacoes(
    abrir_banco: Callable[[], sqlite3.Connection],
    funcoes: Mapping[str, Callable[[], str]],
    agora: datetime,
) -> None:
    """Na subida: cria o briefing padrão (desligado) se ainda não existir."""
    conexao = abrir_banco()
    try:
        garantir_automacao_padrao(conexao, funcoes, agora)
    finally:
        conexao.close()
