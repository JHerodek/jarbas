"""Testes das automações agendadas, com relógio falso: horário, dias, ligar, rodar e falhar."""

import sqlite3
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from alfred.automations import scheduler as sc
from alfred.storage import db, migrate

FUSO = timezone(timedelta(hours=-3))
# 14/12/2026 é segunda-feira.
SEGUNDA_08H = datetime(2026, 12, 14, 8, 0, tzinfo=FUSO)


@pytest.fixture
def conexao(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    conexao = db.abrir(tmp_path / "teste.sqlite")
    migrate.migrar(conexao)
    yield conexao
    conexao.close()


FUNCOES = {"briefing": lambda: "bom dia", "resumo": lambda: "resumo"}


def test_proxima_execucao_no_mesmo_dia_se_o_horario_ainda_nao_passou() -> None:
    proxima = sc.proxima_execucao("09:30", "todos", SEGUNDA_08H)

    assert proxima == datetime(2026, 12, 14, 9, 30, tzinfo=FUSO)


def test_proxima_execucao_pula_para_o_proximo_dia_permitido() -> None:
    proxima = sc.proxima_execucao("07:00", "qua,sex", SEGUNDA_08H)

    assert proxima == datetime(2026, 12, 16, 7, 0, tzinfo=FUSO)


def test_horario_e_dias_invalidos_sao_recusados() -> None:
    with pytest.raises(sc.ErroAutomacao, match="Horário"):
        sc.validar_horario("25:00")
    with pytest.raises(sc.ErroAutomacao, match="Dias"):
        sc.validar_dias("segunda")
    assert sc.validar_dias("sex,seg") == "seg,sex"


def test_criar_nasce_desligada_e_com_proxima_execucao(conexao: sqlite3.Connection) -> None:
    automacao = sc.criar_automacao(
        conexao,
        nome="Briefing diário",
        funcao="briefing",
        horario="07:30",
        dias="todos",
        funcoes_registradas=FUNCOES,
        agora=SEGUNDA_08H,
    )

    assert automacao.ativa is False
    assert automacao.proxima_execucao is not None


def test_funcao_fora_da_lista_e_recusada(conexao: sqlite3.Connection) -> None:
    with pytest.raises(sc.ErroAutomacao, match="desconhecida"):
        sc.criar_automacao(
            conexao,
            nome="X",
            funcao="enviar_email",
            horario="07:00",
            dias="todos",
            funcoes_registradas=FUNCOES,
            agora=SEGUNDA_08H,
        )


def test_nome_vazio_ou_grande_demais_e_recusado(conexao: sqlite3.Connection) -> None:
    with pytest.raises(sc.ErroAutomacao, match="nome"):
        sc.criar_automacao(
            conexao,
            nome="   ",
            funcao="briefing",
            horario="07:00",
            dias="todos",
            funcoes_registradas=FUNCOES,
            agora=SEGUNDA_08H,
        )


def _criar(conexao: sqlite3.Connection, horario: str = "09:00", funcao: str = "briefing") -> str:
    return sc.criar_automacao(
        conexao,
        nome=f"{funcao} {horario}",
        funcao=funcao,
        horario=horario,
        dias="todos",
        funcoes_registradas=FUNCOES,
        agora=SEGUNDA_08H,
    ).id


def test_automacao_desligada_nunca_roda(conexao: sqlite3.Connection) -> None:
    _criar(conexao)

    resultados = sc.executar_vencidas(conexao, FUNCOES, SEGUNDA_08H + timedelta(days=2))

    assert resultados == {}


def test_ligar_recalcula_a_proxima_execucao_a_partir_de_agora(conexao: sqlite3.Connection) -> None:
    automacao_id = _criar(conexao, horario="07:00")

    sc.definir_ativa(conexao, automacao_id, True, SEGUNDA_08H)
    ligada = sc.ler_automacao(conexao, automacao_id)

    assert ligada.ativa is True
    assert ligada.proxima_execucao == datetime(2026, 12, 15, 7, 0, tzinfo=FUSO).isoformat()


def test_roda_quando_vence_e_agenda_a_proxima(conexao: sqlite3.Connection) -> None:
    automacao_id = _criar(conexao, horario="09:00")
    sc.definir_ativa(conexao, automacao_id, True, SEGUNDA_08H)
    dez_horas = datetime(2026, 12, 14, 10, 0, tzinfo=FUSO)

    resultados = sc.executar_vencidas(conexao, FUNCOES, dez_horas)

    assert resultados == {automacao_id: "bom dia"}
    depois = sc.ler_automacao(conexao, automacao_id)
    assert depois.ultima_execucao == dez_horas.isoformat()
    assert depois.ultimo_erro is None
    assert depois.proxima_execucao == datetime(2026, 12, 15, 9, 0, tzinfo=FUSO).isoformat()


def test_falha_de_uma_automacao_nao_derruba_as_outras(conexao: sqlite3.Connection) -> None:
    ruim = _criar(conexao, horario="09:00", funcao="briefing")
    boa = _criar(conexao, horario="09:00", funcao="resumo")
    sc.definir_ativa(conexao, ruim, True, SEGUNDA_08H)
    sc.definir_ativa(conexao, boa, True, SEGUNDA_08H)

    def quebra() -> str:
        raise ConnectionError("sessão expirada https://secreto.exemplo/token=abc")

    funcoes = {"briefing": quebra, "resumo": lambda: "ok"}
    resultados = sc.executar_vencidas(conexao, funcoes, datetime(2026, 12, 14, 10, 0, tzinfo=FUSO))

    assert resultados == {boa: "ok"}
    erro = sc.ler_automacao(conexao, ruim).ultimo_erro
    assert erro == "Falhou: ConnectionError"
    assert "secreto" not in (erro or "")


def test_desligar_impede_a_execucao(conexao: sqlite3.Connection) -> None:
    automacao_id = _criar(conexao, horario="09:00")
    sc.definir_ativa(conexao, automacao_id, True, SEGUNDA_08H)
    sc.definir_ativa(conexao, automacao_id, False, SEGUNDA_08H)

    resultados = sc.executar_vencidas(conexao, FUNCOES, datetime(2026, 12, 14, 10, 0, tzinfo=FUSO))

    assert resultados == {}
    assert sc.ler_automacao(conexao, automacao_id).proxima_execucao is None


def test_apagar_remove_a_automacao(conexao: sqlite3.Connection) -> None:
    automacao_id = _criar(conexao)

    sc.apagar_automacao(conexao, automacao_id)

    assert sc.listar_automacoes(conexao) == []
    with pytest.raises(sc.ErroAutomacao, match="não encontrada"):
        sc.ler_automacao(conexao, automacao_id)


def test_horario_com_quebra_de_linha_e_recusado() -> None:
    with pytest.raises(sc.ErroAutomacao, match="Horário"):
        sc.validar_horario("07:30\n")
    assert sc.validar_horario("07:30") == "07:30"


def test_edicao_durante_a_execucao_vale_para_a_proxima(conexao: sqlite3.Connection) -> None:
    automacao_id = _criar(conexao, horario="09:00", funcao="briefing")
    sc.definir_ativa(conexao, automacao_id, True, SEGUNDA_08H)
    dez_horas = datetime(2026, 12, 14, 10, 0, tzinfo=FUSO)

    def edita_enquanto_roda() -> str:
        sc.editar_automacao(
            conexao, automacao_id, nome="Briefing", horario="18:30", dias="todos", agora=dez_horas
        )
        return "ok"

    sc.executar_vencidas(conexao, {"briefing": edita_enquanto_roda}, dez_horas)

    depois = sc.ler_automacao(conexao, automacao_id)
    assert depois.proxima_execucao == datetime(2026, 12, 14, 18, 30, tzinfo=FUSO).isoformat()


def test_desligar_durante_a_execucao_nao_reagenda(conexao: sqlite3.Connection) -> None:
    automacao_id = _criar(conexao, horario="09:00", funcao="briefing")
    sc.definir_ativa(conexao, automacao_id, True, SEGUNDA_08H)
    dez_horas = datetime(2026, 12, 14, 10, 0, tzinfo=FUSO)

    def desliga_enquanto_roda() -> str:
        sc.definir_ativa(conexao, automacao_id, False, dez_horas)
        return "ok"

    sc.executar_vencidas(conexao, {"briefing": desliga_enquanto_roda}, dez_horas)

    depois = sc.ler_automacao(conexao, automacao_id)
    assert depois.ativa is False
    assert depois.proxima_execucao is None


def test_apagar_durante_a_execucao_nao_quebra(conexao: sqlite3.Connection) -> None:
    automacao_id = _criar(conexao, horario="09:00", funcao="briefing")
    sc.definir_ativa(conexao, automacao_id, True, SEGUNDA_08H)

    def apaga_enquanto_roda() -> str:
        sc.apagar_automacao(conexao, automacao_id)
        return "ok"

    sc.executar_vencidas(
        conexao, {"briefing": apaga_enquanto_roda}, datetime(2026, 12, 14, 10, 0, tzinfo=FUSO)
    )

    assert sc.listar_automacoes(conexao) == []
