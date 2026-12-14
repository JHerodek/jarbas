"""Migração 0005: mensagens do WhatsApp guardadas localmente, com o ponto de cada resumo.

- `mensagens_whatsapp`: mensagens recebidas, com retenção configurável (ver o conector).
- `estado_resumo_whatsapp`: último id resumido de cada conversa, para resumir só o novo.
"""

from __future__ import annotations

import sqlite3


def up(conexao: sqlite3.Connection) -> None:
    conexao.execute(
        """
        CREATE TABLE mensagens_whatsapp (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversa_id TEXT NOT NULL,
            remetente TEXT NOT NULL,
            texto TEXT NOT NULL,
            message_id TEXT NOT NULL DEFAULT '',
            recebido_em TEXT NOT NULL
        )
        """
    )
    conexao.execute(
        "CREATE INDEX idx_mensagens_whatsapp_conversa ON mensagens_whatsapp (conversa_id, id)"
    )
    conexao.execute(
        """
        CREATE UNIQUE INDEX idx_mensagens_whatsapp_mid
        ON mensagens_whatsapp (conversa_id, message_id)
        WHERE message_id <> ''
        """
    )
    conexao.execute(
        """
        CREATE TABLE estado_resumo_whatsapp (
            conversa_id TEXT PRIMARY KEY,
            ultima_mensagem_local INTEGER NOT NULL,
            resumido_em TEXT NOT NULL
        )
        """
    )


def down(conexao: sqlite3.Connection) -> None:
    conexao.execute("DROP TABLE estado_resumo_whatsapp")
    conexao.execute("DROP TABLE mensagens_whatsapp")
