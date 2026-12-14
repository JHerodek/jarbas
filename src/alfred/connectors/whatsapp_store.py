"""Guarda no SQLite as mensagens recebidas pelo WhatsApp, com retenção configurável.

Só o texto das mensagens recebidas é guardado (sem mídia). A conexão com o canal é feita
por `ligar_ao_canal`, que registra um handler no `on_message` do canal. Nada é enviado.
A retenção (padrão de 30 dias) fica na tabela `settings`, na chave `retencao_whatsapp_dias`.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol
from uuid import uuid4

CHAVE_RETENCAO = "retencao_whatsapp_dias"
RETENCAO_PADRAO_DIAS = 30


@dataclass(frozen=True)
class MensagemRecebida:
    """Mensagem recebida, já sem o id interno do banco."""

    conversa_id: str
    remetente: str
    texto: str
    message_id: str
    recebido_em: str


class CanalComHandlers(Protocol):
    def on_message(self, handler: Any) -> None:
        """Registra um callback para mensagens recebidas."""


def retencao_dias(conexao: sqlite3.Connection) -> int:
    """Dias de retenção configurados; valor inválido ou menor que 1 volta ao padrão."""
    linha = conexao.execute(
        "SELECT valor FROM settings WHERE chave = ?", (CHAVE_RETENCAO,)
    ).fetchone()
    if linha is None:
        return RETENCAO_PADRAO_DIAS
    try:
        dias = int(str(linha[0]).strip())
    except ValueError:
        return RETENCAO_PADRAO_DIAS
    return dias if dias >= 1 else RETENCAO_PADRAO_DIAS


def guardar(
    conexao: sqlite3.Connection,
    mensagem: MensagemRecebida,
) -> bool:
    """Guarda uma mensagem. Devolve False se ela já estava guardada (mesmo `message_id`)."""
    if not mensagem.texto.strip():
        return False
    cursor = conexao.execute(
        """
        INSERT OR IGNORE INTO mensagens_whatsapp
            (conversa_id, remetente, texto, message_id, recebido_em)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            mensagem.conversa_id,
            mensagem.remetente,
            mensagem.texto,
            mensagem.message_id,
            mensagem.recebido_em,
        ),
    )
    conexao.commit()
    return cursor.rowcount == 1


def apagar_vencidas(conexao: sqlite3.Connection, agora: datetime | None = None) -> int:
    """Apaga mensagens mais antigas que a retenção. Devolve quantas foram apagadas."""
    referencia = agora if agora is not None else datetime.now(UTC)
    limite = (referencia - timedelta(days=retencao_dias(conexao))).isoformat()
    cursor = conexao.execute("DELETE FROM mensagens_whatsapp WHERE recebido_em < ?", (limite,))
    conexao.commit()
    return cursor.rowcount


def mensagens_depois(
    conexao: sqlite3.Connection, conversa_id: str, depois_da_linha: int
) -> list[tuple[int, MensagemRecebida]]:
    """Mensagens de uma conversa com id interno maior que `depois_da_linha`, em ordem."""
    linhas = conexao.execute(
        """
        SELECT id, conversa_id, remetente, texto, message_id, recebido_em
        FROM mensagens_whatsapp
        WHERE conversa_id = ? AND id > ?
        ORDER BY id
        """,
        (conversa_id, depois_da_linha),
    ).fetchall()
    return [
        (
            int(linha[0]),
            MensagemRecebida(
                conversa_id=str(linha[1]),
                remetente=str(linha[2]),
                texto=str(linha[3]),
                message_id=str(linha[4]),
                recebido_em=str(linha[5]),
            ),
        )
        for linha in linhas
    ]


def rotulo_da_conversa(conexao: sqlite3.Connection, conversa_id: str) -> int:
    """Rótulo numérico da conversa (1, 2, 3...), criado na primeira mensagem e estável depois."""
    conexao.execute(
        """
        INSERT OR IGNORE INTO conversas_whatsapp (conversa_id, rotulo)
        VALUES (?, (SELECT COALESCE(MAX(rotulo), 0) + 1 FROM conversas_whatsapp))
        """,
        (conversa_id,),
    )
    conexao.commit()
    linha = conexao.execute(
        "SELECT rotulo FROM conversas_whatsapp WHERE conversa_id = ?", (conversa_id,)
    ).fetchone()
    return int(linha[0])


def conversa_pelo_rotulo(conexao: sqlite3.Connection, rotulo: int) -> str | None:
    """Id da conversa com esse rótulo, ou None se não houver."""
    linha = conexao.execute(
        "SELECT conversa_id FROM conversas_whatsapp WHERE rotulo = ?", (rotulo,)
    ).fetchone()
    return str(linha[0]) if linha is not None else None


def ligar_ao_canal(
    canal: CanalComHandlers,
    conexao: sqlite3.Connection,
    *,
    permitido: Callable[[], bool] | None = None,
) -> None:
    """Registra no canal um handler que guarda cada mensagem recebida com texto.

    `permitido` é checado a cada mensagem: com a integração desligada, nada é guardado.
    Mensagem sem id recebe um id único, para não sumir por colidir com outra.
    """

    def ao_receber(mensagem: Any) -> None:
        if permitido is not None and not permitido():
            return
        apagar_vencidas(conexao)
        conversa = str(mensagem.conversa_id or mensagem.sender)
        rotulo_da_conversa(conexao, conversa)
        guardar(
            conexao,
            MensagemRecebida(
                conversa_id=conversa,
                remetente=str(mensagem.sender),
                texto=str(mensagem.content),
                message_id=str(mensagem.message_id or f"sem-id-{uuid4()}"),
                recebido_em=datetime.now(UTC).isoformat(),
            ),
        )

    canal.on_message(ao_receber)
