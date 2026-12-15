"""Portão de confirmação: ferramenta externa só roda depois de o usuário confirmar na tela.

O portão não conhece motores. Qualquer motor (Gemini, Foundry Local ou outro) envia
a chamada pelo mesmo caminho, e o resultado é o mesmo.

Garantias:
- a ação guarda a própria ferramenta e uma cópia profunda dos argumentos, então o que
  o usuário confirma é o que roda;
- quem recebe uma ação recebe uma cópia: alterá-la não muda a pendência;
- uma ação roda no máximo uma vez, e falha vira estado próprio, sem nova tentativa;
- as decisões são atômicas (trava).
"""

from __future__ import annotations

import copy
import threading
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import Any

from alfred.tools.registry import FERRAMENTAS_ALFRED, Ferramenta, TipoFerramenta


class EstadoAcao(StrEnum):
    AGUARDANDO = "aguardando"
    CONFIRMADA = "confirmada"
    RECUSADA = "recusada"
    FALHOU = "falhou"


class ErroPortao(Exception):
    """Chamada inválida: ferramenta fora da lista, ação inexistente ou já decidida."""


@dataclass(frozen=True)
class ChamadaFerramenta:
    """Pedido de um motor: nome da ferramenta e argumentos."""

    nome: str
    argumentos: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AcaoPendente:
    """Ação externa com a decisão do usuário pendente. `texto` é o que será feito, exatamente.

    Esta é uma cópia: alterá-la não muda a ação que o portão guarda.
    """

    id: str
    ferramenta: str
    argumentos: Mapping[str, Any]
    texto: str
    estado: EstadoAcao = EstadoAcao.AGUARDANDO
    erro: str | None = None


@dataclass(frozen=True)
class ResultadoChamada:
    """Resultado de um pedido: executado (leitura ou ação confirmada) ou pendente."""

    executada: bool
    saida: str | None = None
    acao: AcaoPendente | None = None


@dataclass
class _Registro:
    """Estado interno de uma ação: a ferramenta resolvida e a cópia dos argumentos."""

    ferramenta: Ferramenta
    argumentos: dict[str, Any]
    acao: AcaoPendente


class PortaoConfirmacao:
    """Decide, para cada chamada, se roda agora ou fica pendente de confirmação."""

    def __init__(self, ferramentas: Mapping[str, Ferramenta] | None = None) -> None:
        self._ferramentas: Mapping[str, Ferramenta] = (
            FERRAMENTAS_ALFRED if ferramentas is None else ferramentas
        )
        for chave, ferramenta in self._ferramentas.items():
            if chave != ferramenta.nome:
                raise ErroPortao(f"Nome de ferramenta inconsistente: {chave} != {ferramenta.nome}.")
        self._pendentes: dict[str, _Registro] = {}
        self._trava = threading.Lock()

    @property
    def ferramentas(self) -> Mapping[str, Ferramenta]:
        """Lista fechada que este portão aceita (a mesma que o motor recebe como esquemas)."""
        return self._ferramentas

    def _ferramenta(self, nome: object) -> Ferramenta:
        if not isinstance(nome, str):
            raise ErroPortao("O nome da ferramenta deve ser texto.")
        ferramenta = self._ferramentas.get(nome)
        if ferramenta is None:
            raise ErroPortao(f"Ferramenta fora da lista do Alfred: {nome}.")
        return ferramenta

    def solicitar(self, chamada: ChamadaFerramenta) -> ResultadoChamada:
        """Roda leitura e ação local direto; ação externa vira pendência e não executa nada.

        Qualquer tipo que não seja `leitura` ou `local` pede confirmação (falha para o lado seguro).
        """
        ferramenta = self._ferramenta(chamada.nome)
        argumentos = copy.deepcopy(dict(chamada.argumentos))
        if ferramenta.tipo in (TipoFerramenta.LEITURA, TipoFerramenta.LOCAL):
            return ResultadoChamada(executada=True, saida=ferramenta.executor(argumentos))

        texto = ferramenta.descrever(argumentos)
        acao_id = uuid.uuid4().hex
        registro = _Registro(
            ferramenta=ferramenta,
            argumentos=argumentos,
            acao=AcaoPendente(acao_id, ferramenta.nome, copy.deepcopy(argumentos), texto),
        )
        with self._trava:
            self._pendentes[acao_id] = registro
        return ResultadoChamada(executada=False, acao=_copia(registro.acao))

    def pendentes(self) -> list[AcaoPendente]:
        with self._trava:
            return [
                _copia(r.acao)
                for r in self._pendentes.values()
                if r.acao.estado is EstadoAcao.AGUARDANDO
            ]

    def confirmar(self, acao_id: str) -> str:
        """Roda a ação pendente. Só roda uma vez, e só se ainda estiver aguardando."""
        with self._trava:
            registro = self._aguardando(acao_id)
            registro.acao = replace(registro.acao, estado=EstadoAcao.CONFIRMADA)
        try:
            return registro.ferramenta.executor(copy.deepcopy(registro.argumentos))
        except Exception as exc:
            with self._trava:
                registro.acao = replace(
                    registro.acao, estado=EstadoAcao.FALHOU, erro=str(exc)[:500]
                )
            raise

    def recusar(self, acao_id: str) -> None:
        """Recusa a ação: ela nunca roda."""
        with self._trava:
            registro = self._aguardando(acao_id)
            registro.acao = replace(registro.acao, estado=EstadoAcao.RECUSADA)

    def estado_de(self, acao_id: str) -> EstadoAcao:
        with self._trava:
            registro = self._pendentes.get(acao_id)
            if registro is None:
                raise ErroPortao("Ação não encontrada.")
            return registro.acao.estado

    def _aguardando(self, acao_id: str) -> _Registro:
        registro = self._pendentes.get(acao_id)
        if registro is None:
            raise ErroPortao("Ação não encontrada.")
        if registro.acao.estado is not EstadoAcao.AGUARDANDO:
            raise ErroPortao("Esta ação já foi decidida.")
        return registro


def _copia(acao: AcaoPendente) -> AcaoPendente:
    return replace(acao, argumentos=copy.deepcopy(dict(acao.argumentos)))


def despachar(portao: PortaoConfirmacao, chamada: ChamadaFerramenta) -> ResultadoChamada:
    """Caminho único de entrada para qualquer motor: a chamada passa sempre pelo portão."""
    return portao.solicitar(chamada)
