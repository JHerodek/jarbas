"""Automações agendadas do Alfred: quando rodar, o quê rodar e o registro da última execução.

Usa o relógio que recebe por parâmetro (tests usam relógio falso). Só dispara funções de
leitura registradas aqui; nenhuma ação externa roda pelo agendador (escolha do usuário:
ação externa só com confirmação na tela, e o agente do OpenJarvis não é usado). Automação
nova nasce desligada. Erro de uma automação é guardado sem conteúdo e não derruba as outras.
"""

from __future__ import annotations

import re
import sqlite3
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Final

DIAS_SEMANA: Final = ("seg", "ter", "qua", "qui", "sex", "sab", "dom")
TODOS_OS_DIAS: Final = "todos"
_HORARIO = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
MAX_NOME = 80
MAX_ERRO = 200


class ErroAutomacao(Exception):
    """Automação recusada: horário, dias, função ou nome inválidos."""


@dataclass(frozen=True)
class Automacao:
    id: str
    nome: str
    funcao: str
    horario: str
    dias: str
    ativa: bool
    proxima_execucao: str | None
    ultima_execucao: str | None
    ultimo_erro: str | None


def validar_horario(horario: str) -> str:
    if not _HORARIO.fullmatch(horario):
        raise ErroAutomacao("Horário inválido. Use HH:MM, de 00:00 a 23:59.")
    return horario


def validar_dias(dias: str) -> str:
    """`todos` ou lista de dias separados por vírgula, como `seg,qua,sex`."""
    if dias == TODOS_OS_DIAS:
        return dias
    partes = [p.strip() for p in dias.split(",") if p.strip()]
    if not partes or any(p not in DIAS_SEMANA for p in partes):
        raise ErroAutomacao("Dias inválidos. Use 'todos' ou uma lista como seg,qua,sex.")
    return ",".join(p for p in DIAS_SEMANA if p in partes)


def proxima_execucao(horario: str, dias: str, agora: datetime) -> datetime:
    """Próximo instante depois de `agora` em que a automação deve rodar."""
    hora, minuto = (int(x) for x in validar_horario(horario).split(":"))
    permitidos = set(DIAS_SEMANA) if dias == TODOS_OS_DIAS else set(dias.split(","))
    candidato = agora.replace(hour=hora, minute=minuto, second=0, microsecond=0)
    for _ in range(8):
        if candidato > agora and DIAS_SEMANA[candidato.weekday()] in permitidos:
            return candidato
        candidato = candidato + timedelta(days=1)
    raise ErroAutomacao("Não há dia permitido para esta automação.")


def criar_automacao(
    conexao: sqlite3.Connection,
    *,
    nome: str,
    funcao: str,
    horario: str,
    dias: str,
    funcoes_registradas: Mapping[str, Callable[[], str]],
    agora: datetime,
) -> Automacao:
    """Cria automação desligada. A função precisa estar na lista de funções de leitura."""
    nome_limpo = " ".join(nome.split())
    if not nome_limpo or len(nome_limpo) > MAX_NOME:
        raise ErroAutomacao(f"O nome precisa ter de 1 a {MAX_NOME} caracteres.")
    if funcao not in funcoes_registradas:
        raise ErroAutomacao("Função desconhecida para automação.")
    horario_ok = validar_horario(horario)
    dias_ok = validar_dias(dias)
    automacao_id = uuid.uuid4().hex
    conexao.execute(
        """
        INSERT INTO automacoes (id, nome, funcao, horario, dias, ativa, proxima_execucao)
        VALUES (?, ?, ?, ?, ?, 0, ?)
        """,
        (
            automacao_id,
            nome_limpo,
            funcao,
            horario_ok,
            dias_ok,
            proxima_execucao(horario_ok, dias_ok, agora).isoformat(),
        ),
    )
    conexao.commit()
    return ler_automacao(conexao, automacao_id)


def ler_automacao(conexao: sqlite3.Connection, automacao_id: str) -> Automacao:
    linha = conexao.execute(
        """
        SELECT id, nome, funcao, horario, dias, ativa, proxima_execucao,
               ultima_execucao, ultimo_erro
        FROM automacoes WHERE id = ?
        """,
        (automacao_id,),
    ).fetchone()
    if linha is None:
        raise ErroAutomacao("Automação não encontrada.")
    return _de_linha(linha)


def listar_automacoes(conexao: sqlite3.Connection) -> list[Automacao]:
    linhas = conexao.execute(
        """
        SELECT id, nome, funcao, horario, dias, ativa, proxima_execucao,
               ultima_execucao, ultimo_erro
        FROM automacoes ORDER BY nome, id
        """
    ).fetchall()
    return [_de_linha(linha) for linha in linhas]


def definir_ativa(
    conexao: sqlite3.Connection, automacao_id: str, ativa: bool, agora: datetime
) -> None:
    """Liga ou desliga. Ao ligar, recalcula a próxima execução a partir de agora."""
    atual = ler_automacao(conexao, automacao_id)
    proxima = proxima_execucao(atual.horario, atual.dias, agora).isoformat() if ativa else None
    conexao.execute(
        "UPDATE automacoes SET ativa = ?, proxima_execucao = ? WHERE id = ?",
        (1 if ativa else 0, proxima, automacao_id),
    )
    conexao.commit()


def apagar_automacao(conexao: sqlite3.Connection, automacao_id: str) -> None:
    conexao.execute("DELETE FROM automacoes WHERE id = ?", (automacao_id,))
    conexao.commit()


def executar_vencidas(
    conexao: sqlite3.Connection,
    funcoes: Mapping[str, Callable[[], str]],
    agora: datetime,
) -> dict[str, str]:
    """Roda as automações ativas vencidas. Devolve {id: resultado}; erro vira ultimo_erro."""
    vencidas = conexao.execute(
        "SELECT id, funcao, horario, dias FROM automacoes "
        "WHERE ativa = 1 AND proxima_execucao IS NOT NULL AND proxima_execucao <= ?",
        (agora.isoformat(),),
    ).fetchall()
    resultados: dict[str, str] = {}
    for automacao_id, funcao, horario, dias in vencidas:
        erro: str | None = None
        try:
            resultados[automacao_id] = funcoes[funcao]()
        except Exception as falha:
            erro = f"Falhou: {type(falha).__name__}"[:MAX_ERRO]
        conexao.execute(
            """
            UPDATE automacoes SET ultima_execucao = ?, ultimo_erro = ?, proxima_execucao = ?
            WHERE id = ?
            """,
            (
                agora.isoformat(),
                erro,
                proxima_execucao(horario, dias, agora).isoformat(),
                automacao_id,
            ),
        )
        conexao.commit()
    return resultados


def _de_linha(linha: tuple[object, ...]) -> Automacao:
    return Automacao(
        id=str(linha[0]),
        nome=str(linha[1]),
        funcao=str(linha[2]),
        horario=str(linha[3]),
        dias=str(linha[4]),
        ativa=bool(linha[5]),
        proxima_execucao=None if linha[6] is None else str(linha[6]),
        ultima_execucao=None if linha[7] is None else str(linha[7]),
        ultimo_erro=None if linha[8] is None else str(linha[8]),
    )
