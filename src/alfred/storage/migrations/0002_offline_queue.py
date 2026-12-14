"""Migração 0002: fila de pedidos feitos offline (`fila_offline`)."""

from __future__ import annotations

import sqlite3


def up(conexao: sqlite3.Connection) -> None:
    conexao.execute(
        """
        CREATE TABLE fila_offline (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            criado_em TEXT NOT NULL,
            tipo TEXT NOT NULL,
            carga TEXT NOT NULL,
            estado TEXT NOT NULL DEFAULT 'pendente'
                CHECK (estado IN ('pendente', 'concluido', 'falhou')),
            tentativas INTEGER NOT NULL DEFAULT 0,
            erro TEXT
        )
        """
    )


def down(conexao: sqlite3.Connection) -> None:
    conexao.execute("DROP TABLE fila_offline")
