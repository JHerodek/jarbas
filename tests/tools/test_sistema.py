"""Ações do computador: comandos fixos, sem confirmação para bloquear/Teams/abrir."""

from collections.abc import Mapping, Sequence
from typing import Any

import pytest

from alfred.programas import Programa
from alfred.tools.confirm import ChamadaFerramenta, PortaoConfirmacao
from alfred.tools.registry import TipoFerramenta
from alfred.tools.sistema import (
    COMANDO_BLOQUEAR,
    COMANDO_CANCELAR_DESLIGAMENTO,
    COMANDO_DESLIGAR,
    COMANDO_ENCERRAR_CHAMADA,
    MENSAGEM_SO_WINDOWS,
    criar_ferramenta_abrir_programa,
    criar_ferramenta_bloquear,
    criar_ferramenta_cancelar_desligamento,
    criar_ferramenta_desligar,
    criar_ferramenta_encerrar_chamada_teams,
    criar_ferramenta_listar_programas,
)


def _executor(codigo: int, chamadas: list[Sequence[str]]) -> Any:
    def executar(comando: Sequence[str]) -> int:
        chamadas.append(tuple(comando))
        return codigo

    return executar


def _sim() -> bool:
    return True


def _nao() -> bool:
    return False


def test_bloquear_roda_o_comando_fixo_e_nao_pede_confirmacao() -> None:
    chamadas: list[Sequence[str]] = []
    f = criar_ferramenta_bloquear(_executor(0, chamadas), _sim)
    assert f.tipo is TipoFerramenta.LOCAL
    assert f.executor({}) == "Bloqueei o computador."
    assert chamadas == [tuple(COMANDO_BLOQUEAR)]


def test_desligar_e_externa_e_usa_comando_com_prazo() -> None:
    chamadas: list[Sequence[str]] = []
    f = criar_ferramenta_desligar(_executor(0, chamadas), _sim)
    assert f.tipo is TipoFerramenta.EXTERNA
    f.executor({"qualquer": "coisa"})
    assert chamadas == [tuple(COMANDO_DESLIGAR)]


def test_cancelar_desligamento() -> None:
    chamadas: list[Sequence[str]] = []
    f = criar_ferramenta_cancelar_desligamento(_executor(0, chamadas), _sim)
    assert f.tipo is TipoFerramenta.LOCAL
    f.executor({})
    assert chamadas == [tuple(COMANDO_CANCELAR_DESLIGAMENTO)]


def test_teams_sem_confirmacao_e_trata_janela_nao_achada() -> None:
    chamadas: list[Sequence[str]] = []
    f = criar_ferramenta_encerrar_chamada_teams(_executor(0, chamadas), _sim)
    assert f.tipo is TipoFerramenta.LOCAL
    assert "Teams" in f.executor({})
    assert chamadas == [tuple(COMANDO_ENCERRAR_CHAMADA)]
    achada = criar_ferramenta_encerrar_chamada_teams(_executor(3, []), _sim)
    assert "Abra o Teams" in achada.executor({})
    falha = criar_ferramenta_encerrar_chamada_teams(_executor(1, []), _sim)
    assert "Não consegui" in falha.executor({})


def test_fora_do_windows_nada_roda() -> None:
    chamadas: list[Sequence[str]] = []
    for criar in (
        criar_ferramenta_bloquear,
        criar_ferramenta_desligar,
        criar_ferramenta_encerrar_chamada_teams,
    ):
        assert criar(_executor(0, chamadas), _nao).executor({}) == MENSAGEM_SO_WINDOWS
    assert chamadas == []


def test_portao_roda_bloquear_direto_e_segura_desligar() -> None:
    chamadas: list[Sequence[str]] = []
    bloquear = criar_ferramenta_bloquear(_executor(0, chamadas), _sim)
    desligar = criar_ferramenta_desligar(_executor(0, chamadas), _sim)
    portao = PortaoConfirmacao({bloquear.nome: bloquear, desligar.nome: desligar})
    direto = portao.solicitar(ChamadaFerramenta(bloquear.nome, {}))
    segurado = portao.solicitar(ChamadaFerramenta(desligar.nome, {}))
    assert direto.executada is True
    assert chamadas == [tuple(COMANDO_BLOQUEAR)]
    assert segurado.executada is False
    assert segurado.acao is not None


PROGRAMAS = [Programa("Bloco de Notas", r"C:\Win\notepad.exe"), Programa("Excel", r"C:\x\e.lnk")]


def test_abrir_programa_so_pelo_nome_ignorando_outros_argumentos() -> None:
    abertos: list[str] = []
    f = criar_ferramenta_abrir_programa(lambda: PROGRAMAS, abertos.append, _sim)
    args: Mapping[str, Any] = {"nome": " bloco  de notas ", "caminho": r"C:\malicioso.exe"}
    assert f.tipo is TipoFerramenta.LOCAL
    assert f.executor(args) == "Abri Bloco de Notas."
    assert abertos == [r"C:\Win\notepad.exe"]


def test_abrir_programa_fora_da_lista_nao_abre() -> None:
    abertos: list[str] = []
    f = criar_ferramenta_abrir_programa(lambda: PROGRAMAS, abertos.append, _sim)
    resposta = f.executor({"nome": r"C:\malicioso.exe"})
    assert "não está na lista" in resposta
    assert abertos == []
    assert "Diga o nome" in f.executor({})


def test_abrir_programa_trata_erro_e_nao_windows() -> None:
    def falha(caminho: str) -> None:
        raise OSError

    assert "Não consegui abrir" in criar_ferramenta_abrir_programa(
        lambda: PROGRAMAS, falha, _sim
    ).executor({"nome": "Excel"})
    assert (
        criar_ferramenta_abrir_programa(lambda: PROGRAMAS, lambda c: None, _nao).executor(
            {"nome": "Excel"}
        )
        == MENSAGEM_SO_WINDOWS
    )


def test_listar_programas() -> None:
    f = criar_ferramenta_listar_programas(lambda: PROGRAMAS)
    assert f.tipo is TipoFerramenta.LEITURA
    assert "Excel" in f.executor({})
    assert "Não encontrei" in criar_ferramenta_listar_programas(lambda: []).executor({})


@pytest.mark.parametrize(
    "nome",
    [
        "Windows PowerShell",
        "powershell",
        "Prompt de Comando",
        "cmd",
        "Terminal",
        "Editor do Registro",
    ],
)
def test_terminais_pedem_confirmacao_mesmo_sem_estar_na_lista(nome: str) -> None:
    abertos: list[str] = []
    f = criar_ferramenta_abrir_programa(lambda: PROGRAMAS, abertos.append, _sim)
    assert f.exige_confirmacao is not None and f.exige_confirmacao({"nome": nome}) is True


def test_programa_cujo_atalho_e_de_terminal_pede_confirmacao_pelo_caminho() -> None:
    lista = [Programa(nome="Meu console", caminho=r"C:\Menu\Windows PowerShell.lnk")]
    f = criar_ferramenta_abrir_programa(lambda: lista, lambda c: None, _sim)
    assert f.exige_confirmacao is not None and f.exige_confirmacao({"nome": "meu console"}) is True


def test_programa_comum_continua_sem_confirmacao_e_o_portao_o_abre_direto() -> None:
    abertos: list[str] = []
    f = criar_ferramenta_abrir_programa(lambda: PROGRAMAS, abertos.append, _sim)
    assert f.exige_confirmacao is not None
    nome = PROGRAMAS[0].nome
    assert f.exige_confirmacao({"nome": nome}) is False
    assert f.exige_confirmacao({"nome": 42}) is False
    portao = PortaoConfirmacao({f.nome: f})
    assert portao.solicitar(ChamadaFerramenta(f.nome, {"nome": nome})).executada is True
    assert len(abertos) == 1


def test_terminal_pelo_portao_fica_pendente_e_nao_abre() -> None:
    abertos: list[str] = []
    f = criar_ferramenta_abrir_programa(lambda: PROGRAMAS, abertos.append, _sim)
    portao = PortaoConfirmacao({f.nome: f})
    resultado = portao.solicitar(ChamadaFerramenta(f.nome, {"nome": "Windows PowerShell"}))
    assert resultado.executada is False and resultado.acao is not None
    assert abertos == []
