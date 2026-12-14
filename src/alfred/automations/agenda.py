"""Agenda do dia: filtro e texto feitos por código, sem motor de IA (script antes de LLM)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from alfred.connectors.outlook_calendar_web import EventoAgenda
from alfred.text import preparar_para_motor

SEM_COMPROMISSOS = "Você não tem compromissos hoje."


def eventos_do_dia(eventos: Sequence[EventoAgenda], dia: date) -> list[EventoAgenda]:
    """Eventos que começam no dia pedido, em ordem de início."""
    return sorted((e for e in eventos if e.inicio.date() == dia), key=lambda e: e.inicio)


def texto_agenda_do_dia(eventos: Sequence[EventoAgenda], dia: date) -> str:
    """Lista em pt-BR dos compromissos do dia. Não passa pelo motor."""
    do_dia = eventos_do_dia(eventos, dia)
    if not do_dia:
        return SEM_COMPROMISSOS
    cabecalho = f"Hoje, {dia.strftime('%d/%m')}: {len(do_dia)} compromisso(s)."
    linhas = [cabecalho]
    for evento in do_dia:
        horario = evento.inicio.strftime("%H:%M")
        if evento.fim is not None:
            horario += f"–{evento.fim.strftime('%H:%M')}"
        titulo = preparar_para_motor(evento.titulo, limite=120) or "(sem título)"
        partes = [horario, titulo]
        local = preparar_para_motor(evento.local, limite=80)
        if local:
            partes.append(local)
        organizador = preparar_para_motor(evento.organizador, limite=60)
        if organizador:
            partes.append(f"organizado por {organizador}")
        if evento.link:
            partes.append(evento.link)
        linhas.append("• " + " · ".join(partes))
    return "\n".join(linhas)
