"""Testes do briefing diário: uma fonte falha e o resto segue; aviso sem conteúdo do erro."""

import sqlite3
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from alfred.automations import daily_briefing as db_briefing
from alfred.automations import scheduler
from alfred.storage import db, migrate

FUSO = timezone(timedelta(hours=-3))
AGORA = datetime(2026, 12, 14, 6, 0, tzinfo=FUSO)


@pytest.fixture
def conexao(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    conexao = db.abrir(tmp_path / "teste.sqlite")
    migrate.migrar(conexao)
    yield conexao
    conexao.close()


def _quebra() -> str:
    raise ConnectionError("sessão expirada https://login.microsoftonline.com/?token=segredo")


def test_fonte_que_falha_nao_derruba_as_outras() -> None:
    fontes = [
        ("Agenda", lambda: "09:00 reunião"),
        ("Teams", _quebra),
        ("E-mails", lambda: "3 não lidos"),
    ]

    secoes = db_briefing.montar_briefing(fontes)

    assert [s.falhou for s in secoes] == [False, True, False]
    assert secoes[0].texto == "09:00 reunião"
    assert secoes[2].texto == "3 não lidos"


def test_aviso_de_falha_nao_traz_o_conteudo_do_erro() -> None:
    secoes = db_briefing.montar_briefing([("Teams", _quebra)])

    texto = db_briefing.texto_do_briefing(secoes)

    assert "Não consegui ler teams agora" in texto
    assert "segredo" not in texto
    assert "microsoftonline" not in texto


def test_fonte_sem_novidade_mostra_nada_de_novo() -> None:
    secoes = db_briefing.montar_briefing([("WhatsApp", lambda: "   ")])

    assert secoes[0].texto == "Nada de novo."
    assert secoes[0].falhou is False


def test_briefing_junta_todas_as_secoes_em_pt_br() -> None:
    funcao = db_briefing.criar_funcao_briefing(
        [("Agenda", lambda: "vazia"), ("Reuniões de ontem", _quebra)]
    )

    texto = funcao()

    assert texto.startswith("Bom dia.")
    assert "\nAgenda\nvazia" in texto
    assert "Reuniões de ontem" in texto


def test_automacao_padrao_nasce_desligada_e_nao_duplica(conexao: sqlite3.Connection) -> None:
    funcoes = {db_briefing.FUNCAO_BRIEFING: lambda: "ok"}

    primeira = db_briefing.garantir_automacao_padrao(conexao, funcoes, AGORA)
    segunda = db_briefing.garantir_automacao_padrao(conexao, funcoes, AGORA)

    assert primeira.ativa is False
    assert primeira.horario == "07:30"
    assert segunda.id == primeira.id
    assert len(scheduler.listar_automacoes(conexao)) == 1


def test_briefing_roda_pelo_agendador_quando_ligado(conexao: sqlite3.Connection) -> None:
    briefing = db_briefing.criar_funcao_briefing([("Agenda", lambda: "09:00 reunião")])
    funcoes = {db_briefing.FUNCAO_BRIEFING: briefing}
    automacao = db_briefing.garantir_automacao_padrao(conexao, funcoes, AGORA)
    scheduler.definir_ativa(conexao, automacao.id, True, AGORA)

    resultados = scheduler.executar_vencidas(conexao, funcoes, AGORA + timedelta(days=1))

    assert "09:00 reunião" in resultados[automacao.id]
