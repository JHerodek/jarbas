"""Migração 0007: rótulo estável de cada conversa do WhatsApp ("Contato 1", "Contato 2"...).

O motor só vê o rótulo; o número ou o id da conversa fica no banco e na tela de confirmação.
"""

from __future__ import annotations

import sqlite3


def up(conexao: sqlite3.Connection) -> None:
    conexao.execute(
        """
        CREATE TABLE conversas_whatsapp (
            conversa_id TEXT PRIMARY KEY,
            rotulo INTEGER NOT NULL UNIQUE
        )
        """
    )


def down(conexao: sqlite3.Connection) -> None:
    conexao.execute("DROP TABLE conversas_whatsapp")
