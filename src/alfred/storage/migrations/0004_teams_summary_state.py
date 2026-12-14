"""Migração 0004: último ponto resumido de cada chat do Teams (`estado_resumo_teams`)."""

from __future__ import annotations

import sqlite3


def up(conexao: sqlite3.Connection) -> None:
    conexao.execute(
        """
        CREATE TABLE estado_resumo_teams (
            chat_id TEXT PRIMARY KEY,
            ultima_mensagem_id TEXT NOT NULL,
            resumido_em TEXT NOT NULL
        )
        """
    )


def down(conexao: sqlite3.Connection) -> None:
    conexao.execute("DROP TABLE estado_resumo_teams")
