"""Fila de pedidos que exigem rede (Outlook, Teams, WhatsApp), guardada no SQLite.

Pedidos feitos offline entram na fila e rodam quando a rede volta. Quem executa
cada pedido é injetado, para que a fila não conheça conectores.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

ESTADO_PENDENTE = "pendente"
ESTADO_CONCLUIDO = "concluido"
ESTADO_FALHOU = "falhou"

# O executor devolve o texto do resultado (vira aviso) ou None quando não há o que mostrar.
Executor = Callable[[str, dict[str, Any]], str | None]
LIMITE_AVISOS = 50


@dataclass(frozen=True)
class PedidoEnfileirado:
    id: int
    tipo: str
    carga: dict[str, Any]
    tentativas: int


@dataclass(frozen=True)
class ResumoProcessamento:
    concluidos: int
    falhas: int
    aviso: str | None
    resultados: tuple[str, ...] = field(default=())


def _agora() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class FilaOffline:
    """Operações da fila sobre a tabela `fila_offline`."""

    def __init__(self, conexao: sqlite3.Connection) -> None:
        self._conexao = conexao

    def enfileirar(self, tipo: str, carga: dict[str, Any]) -> int:
        cursor = self._conexao.execute(
            "INSERT INTO fila_offline (criado_em, tipo, carga) VALUES (?, ?, ?)",
            (_agora(), tipo, json.dumps(carga, ensure_ascii=False)),
        )
        return int(cursor.lastrowid or 0)

    def pendentes(self) -> list[PedidoEnfileirado]:
        linhas = self._conexao.execute(
            "SELECT id, tipo, carga, tentativas FROM fila_offline WHERE estado = ? ORDER BY id",
            (ESTADO_PENDENTE,),
        ).fetchall()
        return [PedidoEnfileirado(int(i), str(t), json.loads(c), int(n)) for i, t, c, n in linhas]

    def estado_de(self, pedido_id: int) -> str | None:
        linha = self._conexao.execute(
            "SELECT estado FROM fila_offline WHERE id = ?", (pedido_id,)
        ).fetchone()
        return None if linha is None else str(linha[0])

    def processar(self, executor: Executor, *, rede_disponivel: bool) -> ResumoProcessamento:
        """Roda os pedidos pendentes em ordem, se a rede estiver disponível."""
        if not rede_disponivel:
            return ResumoProcessamento(0, 0, None)

        concluidos = 0
        falhas = 0
        resultados: list[str] = []
        for pedido in self.pendentes():
            try:
                saida = executor(pedido.tipo, pedido.carga)
            except Exception as exc:
                falhas += 1
                self._conexao.execute(
                    "UPDATE fila_offline SET tentativas = tentativas + 1, erro = ?, "
                    "estado = CASE WHEN tentativas + 1 >= 3 THEN ? ELSE estado END "
                    "WHERE id = ?",
                    (str(exc)[:500], ESTADO_FALHOU, pedido.id),
                )
                continue
            self._conexao.execute(
                "UPDATE fila_offline SET estado = ?, erro = NULL WHERE id = ?",
                (ESTADO_CONCLUIDO, pedido.id),
            )
            concluidos += 1
            if saida:
                resultados.append(saida)

        aviso = (
            f"{concluidos} pedido(s) feito(s) offline foram enviados agora." if concluidos else None
        )
        return ResumoProcessamento(concluidos, falhas, aviso, tuple(resultados))


class Avisos:
    """Avisos prontos para a interface, na memória do processo. Leitura esvazia a lista."""

    def __init__(self) -> None:
        self._fila: deque[str] = deque(maxlen=LIMITE_AVISOS)
        self._trava = threading.Lock()

    def adicionar(self, textos: Iterable[str]) -> None:
        with self._trava:
            self._fila.extend(textos)

    def drenar(self) -> list[str]:
        with self._trava:
            textos = list(self._fila)
            self._fila.clear()
            return textos
