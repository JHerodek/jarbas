"""CA-11: o agendador do app roda o briefing só com as fontes ligadas, grava o resultado e para."""

import sqlite3
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from alfred.automations import app_scheduler as ag
from alfred.automations import scheduler as sc
from alfred.automations.daily_briefing import FUNCAO_BRIEFING, NOME_AUTOMACAO_PADRAO
from alfred.storage import db, migrate

FUSO = timezone(timedelta(hours=-3))
SEGUNDA_07H = datetime(2026, 12, 14, 7, 0, tzinfo=FUSO)
SEGUNDA_08H = datetime(2026, 12, 14, 8, 0, tzinfo=FUSO)


@pytest.fixture
def abrir(tmp_path: Path) -> Iterator[Any]:
    caminho = tmp_path / "agendador.sqlite"

    def abrir_banco() -> sqlite3.Connection:
        conexao = db.abrir(caminho)
        migrate.migrar(conexao)
        return conexao

    yield abrir_banco


class ServicosFalsos:
    def __init__(self, ligadas: set[str]) -> None:
        self.ligadas = ligadas

    def integracao_ligada(self, nome: str) -> bool:
        return nome in self.ligadas


def _catalogo_falso(monkeypatch: pytest.MonkeyPatch, chamadas: list[str]) -> None:
    def criar(_servicos: Any) -> dict[str, Any]:
        def ferramenta(nome: str) -> Any:
            def executor(_args: dict[str, Any]) -> str:
                chamadas.append(nome)
                return f"<dados>\nconteúdo de {nome}\n</dados>"

            return SimpleNamespace(executor=executor)

        nomes = ["resumir_emails", "agenda_do_dia", "resumir_teams", "resumir_whatsapp"]
        return {nome: ferramenta(nome) for nome in nomes}

    monkeypatch.setattr(ag, "criar_catalogo", criar)


def test_briefing_so_consulta_fontes_com_integracao_ligada(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    chamadas: list[str] = []
    _catalogo_falso(monkeypatch, chamadas)
    funcoes = ag.funcoes_do_agendador(ServicosFalsos({"outlook_web"}))

    texto = funcoes[FUNCAO_BRIEFING]()

    assert chamadas == ["resumir_emails", "agenda_do_dia"]
    assert "conteúdo de resumir_emails" in texto
    assert "resumir_teams" not in texto
    assert "<dados>" not in texto


def test_briefing_sem_nenhuma_fonte_avisa_em_vez_de_chamar_motor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    chamadas: list[str] = []
    _catalogo_falso(monkeypatch, chamadas)

    texto = ag.funcoes_do_agendador(ServicosFalsos(set()))[FUNCAO_BRIEFING]()

    assert texto == ag.TEXTO_SEM_FONTES
    assert chamadas == []


def test_preparar_cria_briefing_padrao_desligado_uma_vez(abrir: Any) -> None:
    funcoes = {FUNCAO_BRIEFING: lambda: "ok"}

    ag.preparar_automacoes(abrir, funcoes, SEGUNDA_07H)
    ag.preparar_automacoes(abrir, funcoes, SEGUNDA_07H)

    conexao = abrir()
    automacoes = sc.listar_automacoes(conexao)
    conexao.close()
    padroes = [a for a in automacoes if a.nome == NOME_AUTOMACAO_PADRAO]
    assert len(padroes) == 1
    assert padroes[0].ativa is False


def test_rodar_uma_vez_grava_resultado_da_automacao_vencida(abrir: Any) -> None:
    funcoes = {FUNCAO_BRIEFING: lambda: "bom dia"}
    ag.preparar_automacoes(abrir, funcoes, SEGUNDA_07H)
    conexao = abrir()
    automacao = sc.listar_automacoes(conexao)[0]
    sc.definir_ativa(conexao, automacao.id, True, SEGUNDA_07H)
    conexao.close()

    ag.rodar_uma_vez(abrir, funcoes, SEGUNDA_08H + timedelta(days=1))

    conexao = abrir()
    atual = sc.ler_automacao(conexao, automacao.id)
    conexao.close()
    assert atual.ultimo_resultado == "bom dia"


def test_thread_do_agendador_roda_e_para_quando_pedido(abrir: Any) -> None:
    import time

    chamadas: list[datetime] = []

    def relogio() -> datetime:
        chamadas.append(SEGUNDA_08H)
        return SEGUNDA_08H

    parar = ag.iniciar_agendador(abrir, {}, relogio=relogio, intervalo=0.01)
    prazo = time.monotonic() + 2
    while not chamadas and time.monotonic() < prazo:
        time.sleep(0.01)
    parar.set()
    depois_de_parar = len(chamadas)
    time.sleep(0.05)

    assert depois_de_parar >= 1
    assert len(chamadas) == depois_de_parar


def test_falha_no_agendador_so_loga_o_tipo_do_erro(
    abrir: Any, caplog: pytest.LogCaptureFixture
) -> None:
    def quebra() -> str:
        raise ValueError("conteúdo sensível do e-mail")

    funcoes = {FUNCAO_BRIEFING: quebra}
    ag.preparar_automacoes(abrir, funcoes, SEGUNDA_07H)
    conexao = abrir()
    automacao = sc.listar_automacoes(conexao)[0]
    sc.definir_ativa(conexao, automacao.id, True, SEGUNDA_07H)
    conexao.close()

    with caplog.at_level("WARNING"):
        ag.rodar_uma_vez(abrir, funcoes, SEGUNDA_08H + timedelta(days=1))

    conexao = abrir()
    atual = sc.ler_automacao(conexao, automacao.id)
    conexao.close()
    assert atual.ultimo_erro is not None
    assert "conteúdo sensível" not in atual.ultimo_erro
    assert "conteúdo sensível" not in caplog.text
