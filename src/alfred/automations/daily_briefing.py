"""Briefing diário: junta as fontes num resumo único em pt-BR, sem derrubar o resto.

Cada fonte é uma função sem argumentos que devolve texto. Se uma falhar (sessão expirada,
sem rede, erro qualquer), o briefing mostra um aviso curto para ela e segue com as outras.
O aviso não traz o texto da exceção, porque ela pode conter endereço ou token.
A automação padrão nasce desligada: quem liga é o usuário (escolha do plano).
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

from alfred.automations import scheduler

NOME_AUTOMACAO_PADRAO = "Briefing diário"
FUNCAO_BRIEFING = "briefing_diario"
TITULO_BRIEFING = "Bom dia. Aqui está o seu briefing de hoje."
AVISO_FONTE = "Não consegui ler {nome} agora. Tente de novo mais tarde."


@dataclass(frozen=True)
class SecaoBriefing:
    titulo: str
    texto: str
    falhou: bool


def montar_briefing(fontes: Sequence[tuple[str, Callable[[], str]]]) -> list[SecaoBriefing]:
    """Uma seção por fonte, na ordem dada. Fonte com erro vira seção de aviso."""
    secoes: list[SecaoBriefing] = []
    for titulo, buscar in fontes:
        try:
            texto = buscar().strip()
        except Exception:
            secoes.append(SecaoBriefing(titulo, AVISO_FONTE.format(nome=titulo.lower()), True))
            continue
        secoes.append(SecaoBriefing(titulo, texto or "Nada de novo.", False))
    return secoes


def texto_do_briefing(secoes: Sequence[SecaoBriefing]) -> str:
    """Texto único em pt-BR, com um título por seção."""
    partes = [TITULO_BRIEFING]
    for secao in secoes:
        partes.append(f"\n{secao.titulo}\n{secao.texto}")
    return "\n".join(partes)


def criar_funcao_briefing(
    fontes: Sequence[tuple[str, Callable[[], str]]],
) -> Callable[[], str]:
    """Função que o agendador roda: monta o briefing com as fontes dadas."""

    def briefing() -> str:
        return texto_do_briefing(montar_briefing(fontes))

    return briefing


def garantir_automacao_padrao(
    conexao: sqlite3.Connection,
    funcoes_registradas: Mapping[str, Callable[[], str]],
    agora: datetime,
) -> scheduler.Automacao:
    """Cria o briefing padrão, desligado, na primeira vez. Nas seguintes, só devolve o existente."""
    for existente in scheduler.listar_automacoes(conexao):
        if existente.funcao == FUNCAO_BRIEFING:
            return existente
    return scheduler.criar_automacao(
        conexao,
        nome=NOME_AUTOMACAO_PADRAO,
        funcao=FUNCAO_BRIEFING,
        horario="07:30",
        dias=scheduler.TODOS_OS_DIAS,
        funcoes_registradas=funcoes_registradas,
        agora=agora,
    )
