"""Agenda do dia: filtro e texto por código, sem motor."""

from datetime import date, datetime

from alfred.automations.agenda import SEM_COMPROMISSOS, eventos_do_dia, texto_agenda_do_dia
from alfred.connectors.outlook_calendar_web import EventoAgenda

HOJE = date(2026, 12, 14)


def _evento(
    id_: str,
    inicio: datetime,
    titulo: str = "Reunião",
    *,
    fim: datetime | None = None,
    link: str | None = None,
) -> EventoAgenda:
    return EventoAgenda(
        id=id_,
        titulo=titulo,
        inicio=inicio,
        fim=fim,
        local="Teams",
        link=link,
        organizador="Ana Exemplo <ana@empresa.com.br>",
    )


def test_filtra_o_dia_e_ordena_por_inicio() -> None:
    eventos = [
        _evento("b", datetime(2026, 12, 14, 15, 0)),
        _evento("x", datetime(2026, 12, 15, 9, 0)),
        _evento("a", datetime(2026, 12, 14, 9, 0)),
    ]
    assert [e.id for e in eventos_do_dia(eventos, HOJE)] == ["a", "b"]


def test_texto_do_dia_sem_compromissos() -> None:
    assert texto_agenda_do_dia([], HOJE) == SEM_COMPROMISSOS


def test_texto_do_dia_lista_horario_e_titulo() -> None:
    eventos = [
        _evento(
            "a",
            datetime(2026, 12, 14, 9, 0),
            "Daily",
            fim=datetime(2026, 12, 14, 9, 30),
            link="https://teams.example.test/l/x",
        )
    ]
    texto = texto_agenda_do_dia(eventos, HOJE)
    assert texto.startswith("Hoje, 14/12: 1 compromisso(s).")
    assert "09:00–09:30 · Daily · Teams" in texto
    assert "https://teams.example.test/l/x" in texto
    assert "ana@empresa.com.br" not in texto
    assert "[e-mail]" in texto


def test_titulo_com_marcadores_aparece_inteiro_na_agenda() -> None:
    evento = EventoAgenda(
        id="1",
        titulo="Enviado de novo: Call <A>",
        inicio=datetime(2026, 12, 14, 9, 0),
        fim=None,
        local="",
        link=None,
        organizador="",
    )
    assert "Enviado de novo: Call <A>" in texto_agenda_do_dia([evento], date(2026, 12, 14))
