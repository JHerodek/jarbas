"""Portão de confirmação: externa só roda com confirmação; leitura roda direto; motores iguais.

Ferramentas e motores são falsos. Nenhum teste toca em conta real.
"""

from collections.abc import Mapping
from typing import Any

import pytest

from alfred.tools.confirm import (
    ChamadaFerramenta,
    ErroPortao,
    EstadoAcao,
    PortaoConfirmacao,
    despachar,
)
from alfred.tools.registry import Ferramenta, TipoFerramenta

CHAMADAS: list[tuple[str, dict[str, Any]]] = []


def _executor(nome: str) -> Any:
    def executar(args: Mapping[str, Any]) -> str:
        CHAMADAS.append((nome, dict(args)))
        return f"{nome} feito"

    return executar


def _descrever(args: Mapping[str, Any]) -> str:
    return f"Enviar mensagem para {args['para']}: {args['texto']}"


LEITURA = Ferramenta(
    "ler_caixa", TipoFerramenta.LEITURA, "Lê a caixa de entrada", _executor("ler_caixa"), _descrever
)
EXTERNA = Ferramenta(
    "enviar_mensagem",
    TipoFerramenta.EXTERNA,
    "Envia mensagem",
    _executor("enviar_mensagem"),
    _descrever,
)
FERRAMENTAS = {f.nome: f for f in (LEITURA, EXTERNA)}


@pytest.fixture(autouse=True)
def limpar_chamadas() -> None:
    CHAMADAS.clear()


def test_leitura_roda_sem_confirmacao() -> None:
    portao = PortaoConfirmacao(FERRAMENTAS)

    resultado = portao.solicitar(ChamadaFerramenta("ler_caixa", {}))

    assert resultado.executada is True
    assert resultado.saida == "ler_caixa feito"
    assert CHAMADAS == [("ler_caixa", {})]


def test_externa_fica_bloqueada_sem_confirmacao() -> None:
    portao = PortaoConfirmacao(FERRAMENTAS)

    resultado = portao.solicitar(
        ChamadaFerramenta("enviar_mensagem", {"para": "Ana", "texto": "Oi"})
    )

    assert resultado.executada is False
    assert resultado.acao is not None
    assert resultado.acao.estado is EstadoAcao.AGUARDANDO
    assert CHAMADAS == [], "ação externa não pode rodar antes da confirmação"


def test_texto_da_confirmacao_e_o_que_sera_feito() -> None:
    portao = PortaoConfirmacao(FERRAMENTAS)

    acao = portao.solicitar(
        ChamadaFerramenta("enviar_mensagem", {"para": "Ana", "texto": "Oi"})
    ).acao

    assert acao is not None
    assert acao.texto == "Enviar mensagem para Ana: Oi"
    assert [a.id for a in portao.pendentes()] == [acao.id]


def test_externa_roda_depois_da_confirmacao_e_so_uma_vez() -> None:
    portao = PortaoConfirmacao(FERRAMENTAS)
    acao = portao.solicitar(
        ChamadaFerramenta("enviar_mensagem", {"para": "Ana", "texto": "Oi"})
    ).acao
    assert acao is not None

    saida = portao.confirmar(acao.id)

    assert saida == "enviar_mensagem feito"
    assert CHAMADAS == [("enviar_mensagem", {"para": "Ana", "texto": "Oi"})]
    with pytest.raises(ErroPortao, match="já foi decidida"):
        portao.confirmar(acao.id)
    assert len(CHAMADAS) == 1


def test_recusada_nunca_roda() -> None:
    portao = PortaoConfirmacao(FERRAMENTAS)
    acao = portao.solicitar(
        ChamadaFerramenta("enviar_mensagem", {"para": "Ana", "texto": "Oi"})
    ).acao
    assert acao is not None

    portao.recusar(acao.id)

    assert portao.estado_de(acao.id) is EstadoAcao.RECUSADA
    assert CHAMADAS == []
    with pytest.raises(ErroPortao):
        portao.confirmar(acao.id)
    assert CHAMADAS == []


def test_ferramenta_fora_da_lista_e_recusada() -> None:
    portao = PortaoConfirmacao(FERRAMENTAS)

    with pytest.raises(ErroPortao, match="fora da lista"):
        portao.solicitar(ChamadaFerramenta("apagar_tudo", {}))


def test_acao_desconhecida_e_recusada() -> None:
    portao = PortaoConfirmacao(FERRAMENTAS)

    with pytest.raises(ErroPortao, match="não encontrada"):
        portao.confirmar("nao-existe")


def _motor_falso(nome: str, portao: PortaoConfirmacao) -> Any:
    """Motor falso: envia a mesma chamada pelo mesmo caminho, como qualquer motor faria."""

    def pedir(args: dict[str, Any]) -> Any:
        return despachar(portao, ChamadaFerramenta("enviar_mensagem", args))

    return pedir


@pytest.mark.parametrize("nome_motor", ["gemini_falso", "foundry_falso"])
def test_dois_motores_falsos_recebem_o_mesmo_portao(nome_motor: str) -> None:
    portao = PortaoConfirmacao(FERRAMENTAS)
    pedir = _motor_falso(nome_motor, portao)

    resultado = pedir({"para": "Ana", "texto": "Oi"})

    assert resultado.executada is False
    assert resultado.acao is not None
    assert resultado.acao.texto == "Enviar mensagem para Ana: Oi"
    assert CHAMADAS == []


def test_comportamento_igual_entre_motores_falsos() -> None:
    portao = PortaoConfirmacao(FERRAMENTAS)
    pedir_a = _motor_falso("gemini_falso", portao)
    pedir_b = _motor_falso("foundry_falso", portao)

    acao_a = pedir_a({"para": "Ana", "texto": "Oi"}).acao
    acao_b = pedir_b({"para": "Ana", "texto": "Oi"}).acao

    assert acao_a is not None and acao_b is not None
    assert acao_a.texto == acao_b.texto
    assert acao_a.estado is acao_b.estado is EstadoAcao.AGUARDANDO
    portao.confirmar(acao_b.id)
    assert CHAMADAS == [("enviar_mensagem", {"para": "Ana", "texto": "Oi"})]


def test_lista_padrao_do_alfred_comeca_vazia() -> None:
    from alfred.tools import FERRAMENTAS_ALFRED

    assert len(FERRAMENTAS_ALFRED) == 0


def test_alterar_a_copia_recebida_nao_muda_a_pendencia() -> None:
    portao = PortaoConfirmacao(FERRAMENTAS)
    acao = portao.solicitar(
        ChamadaFerramenta("enviar_mensagem", {"para": "Ana", "texto": "Oi"})
    ).acao
    assert acao is not None

    acao.argumentos["para"] = "Bruno"  # type: ignore[index]
    portao.confirmar(acao.id)

    assert CHAMADAS == [("enviar_mensagem", {"para": "Ana", "texto": "Oi"})]


def test_argumento_aninhado_alterado_depois_nao_muda_o_que_roda() -> None:
    portao = PortaoConfirmacao(FERRAMENTAS)
    argumentos: dict[str, Any] = {"para": "Ana", "texto": "Oi", "anexos": ["a.txt"]}
    acao = portao.solicitar(ChamadaFerramenta("enviar_mensagem", argumentos)).acao
    assert acao is not None

    argumentos["anexos"].append("segredo.txt")
    portao.confirmar(acao.id)

    assert CHAMADAS == [("enviar_mensagem", {"para": "Ana", "texto": "Oi", "anexos": ["a.txt"]})]


def test_falha_do_executor_fica_como_falhou_e_nao_roda_de_novo() -> None:
    def quebrado(_args: Mapping[str, Any]) -> str:
        raise RuntimeError("serviço caiu no meio do envio")

    ferramenta = Ferramenta("enviar_quebrada", TipoFerramenta.EXTERNA, "x", quebrado, _descrever)
    portao = PortaoConfirmacao({"enviar_quebrada": ferramenta})
    acao = portao.solicitar(
        ChamadaFerramenta("enviar_quebrada", {"para": "Ana", "texto": "Oi"})
    ).acao
    assert acao is not None

    with pytest.raises(RuntimeError):
        portao.confirmar(acao.id)

    assert portao.estado_de(acao.id) is EstadoAcao.FALHOU
    with pytest.raises(ErroPortao, match="já foi decidida"):
        portao.confirmar(acao.id)


def test_chave_diferente_do_nome_da_ferramenta_e_recusada_na_montagem() -> None:
    with pytest.raises(ErroPortao, match="inconsistente"):
        PortaoConfirmacao({"outro": LEITURA})


def test_nome_nao_textual_gera_erro_do_portao() -> None:
    portao = PortaoConfirmacao(FERRAMENTAS)

    with pytest.raises(ErroPortao, match="deve ser texto"):
        portao.solicitar(ChamadaFerramenta(["ler_caixa"], {}))  # type: ignore[arg-type]


class _Relogio:
    def __init__(self) -> None:
        self.agora = 1000.0

    def __call__(self) -> float:
        return self.agora


def test_acao_esquecida_expira_e_nao_roda() -> None:
    relogio = _Relogio()
    portao = PortaoConfirmacao(FERRAMENTAS, validade_segundos=600, relogio=relogio)
    resultado = portao.solicitar(ChamadaFerramenta("enviar_mensagem", {"para": "a", "texto": "x"}))
    assert resultado.acao is not None
    relogio.agora += 601

    assert portao.pendentes() == []
    assert portao.estado_de(resultado.acao.id) is EstadoAcao.EXPIRADA
    with pytest.raises(ErroPortao, match="expirou"):
        portao.confirmar(resultado.acao.id)
    assert CHAMADAS == []


def test_acao_dentro_do_prazo_ainda_roda() -> None:
    relogio = _Relogio()
    portao = PortaoConfirmacao(FERRAMENTAS, validade_segundos=600, relogio=relogio)
    resultado = portao.solicitar(ChamadaFerramenta("enviar_mensagem", {"para": "a", "texto": "x"}))
    assert resultado.acao is not None
    relogio.agora += 599

    assert portao.confirmar(resultado.acao.id) == "enviar_mensagem feito"


def test_registros_antigos_sao_esquecidos() -> None:
    relogio = _Relogio()
    portao = PortaoConfirmacao(FERRAMENTAS, validade_segundos=600, relogio=relogio)
    resultado = portao.solicitar(ChamadaFerramenta("enviar_mensagem", {"para": "a", "texto": "x"}))
    assert resultado.acao is not None
    portao.recusar(resultado.acao.id)
    relogio.agora += 1300
    portao.pendentes()

    with pytest.raises(ErroPortao, match="não encontrada"):
        portao.estado_de(resultado.acao.id)


def test_local_com_predicado_pede_confirmacao_so_quando_o_predicado_manda() -> None:
    local = Ferramenta(
        "abrir",
        TipoFerramenta.LOCAL,
        "Abre",
        _executor("abrir"),
        lambda a: f"Abrir {a['nome']}",
        exige_confirmacao=lambda a: a["nome"] == "perigoso",
    )
    portao = PortaoConfirmacao({"abrir": local})

    livre = portao.solicitar(ChamadaFerramenta("abrir", {"nome": "calc"}))
    assert livre.executada is True

    preso = portao.solicitar(ChamadaFerramenta("abrir", {"nome": "perigoso"}))
    assert preso.executada is False and preso.acao is not None
    assert CHAMADAS == [("abrir", {"nome": "calc"})]
