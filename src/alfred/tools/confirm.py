"""Portão de confirmação: ferramenta externa só roda depois de o usuário confirmar na tela.

O portão não conhece motores. Qualquer motor (Gemini, Foundry Local ou outro) envia
a chamada pelo mesmo caminho, e o resultado é o mesmo.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from alfred.tools.registry import FERRAMENTAS_ALFRED, Ferramenta, TipoFerramenta


class EstadoAcao(StrEnum):
    AGUARDANDO = "aguardando"
    CONFIRMADA = "confirmada"
    RECUSADA = "recusada"


class ErroPortao(Exception):
    """Chamada inválida: ferramenta fora da lista, ação inexistente ou já decidida."""


@dataclass(frozen=True)
class ChamadaFerramenta:
    """Pedido de um motor: nome da ferramenta e argumentos."""

    nome: str
    argumentos: Mapping[str, Any] = field(default_factory=dict)


@dataclass
class AcaoPendente:
    """Ação externa esperando a decisão do usuário. `texto` é o que será feito, exatamente."""

    id: str
    ferramenta: str
    argumentos: dict[str, Any]
    texto: str
    estado: EstadoAcao = EstadoAcao.AGUARDANDO


@dataclass(frozen=True)
class ResultadoChamada:
    """Resultado de um pedido: executado (leitura ou ação confirmada) ou pendente."""

    executada: bool
    saida: str | None = None
    acao: AcaoPendente | None = None


class PortaoConfirmacao:
    """Decide, para cada chamada, se roda agora ou fica pendente de confirmação."""

    def __init__(self, ferramentas: Mapping[str, Ferramenta] | None = None) -> None:
        self._ferramentas: Mapping[str, Ferramenta] = (
            FERRAMENTAS_ALFRED if ferramentas is None else ferramentas
        )
        self._pendentes: dict[str, AcaoPendente] = {}

    def _ferramenta(self, nome: str) -> Ferramenta:
        ferramenta = self._ferramentas.get(nome)
        if ferramenta is None:
            raise ErroPortao(f"Ferramenta fora da lista do Alfred: {nome}.")
        return ferramenta

    def solicitar(self, chamada: ChamadaFerramenta) -> ResultadoChamada:
        """Roda leitura direto; para ação externa, cria uma pendência e não executa nada."""
        ferramenta = self._ferramenta(chamada.nome)
        argumentos = dict(chamada.argumentos)
        if ferramenta.tipo is TipoFerramenta.LEITURA:
            return ResultadoChamada(executada=True, saida=ferramenta.executor(argumentos))

        acao = AcaoPendente(
            id=uuid.uuid4().hex,
            ferramenta=ferramenta.nome,
            argumentos=argumentos,
            texto=ferramenta.descrever(argumentos),
        )
        self._pendentes[acao.id] = acao
        return ResultadoChamada(executada=False, acao=acao)

    def pendentes(self) -> list[AcaoPendente]:
        return [a for a in self._pendentes.values() if a.estado is EstadoAcao.AGUARDANDO]

    def confirmar(self, acao_id: str) -> str:
        """Roda a ação pendente. Só roda uma vez e só se ainda estiver aguardando."""
        acao = self._pendente(acao_id)
        acao.estado = EstadoAcao.CONFIRMADA
        return self._ferramenta(acao.ferramenta).executor(acao.argumentos)

    def recusar(self, acao_id: str) -> None:
        """Recusa a ação: ela nunca roda."""
        acao = self._pendente(acao_id)
        acao.estado = EstadoAcao.RECUSADA

    def _pendente(self, acao_id: str) -> AcaoPendente:
        acao = self._pendentes.get(acao_id)
        if acao is None:
            raise ErroPortao("Ação não encontrada.")
        if acao.estado is not EstadoAcao.AGUARDANDO:
            raise ErroPortao("Esta ação já foi decidida.")
        return acao


def despachar(portao: PortaoConfirmacao, chamada: ChamadaFerramenta) -> ResultadoChamada:
    """Caminho único de entrada para qualquer motor: a chamada passa sempre pelo portão."""
    return portao.solicitar(chamada)
