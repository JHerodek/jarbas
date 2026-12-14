"""Migração 0003: resumos de reuniões guardados localmente (`resumos_reuniao`)."""

from __future__ import annotations

import sqlite3


def up(conexao: sqlite3.Connection) -> None:
    conexao.execute(
        """
        CREATE TABLE resumos_reuniao (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT NOT NULL,
            dia TEXT NOT NULL,
            criado_em TEXT NOT NULL,
            partes INTEGER NOT NULL CHECK (partes >= 1),
            resumo TEXT NOT NULL,
            UNIQUE (titulo, dia)
        )
        """
    )


def down(conexao: sqlite3.Connection) -> None:
    conexao.execute("DROP TABLE resumos_reuniao")
