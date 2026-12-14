"""Migração 0001: tabela `settings` (chave e valor) do banco local."""

from __future__ import annotations

import sqlite3


def up(conexao: sqlite3.Connection) -> None:
    conexao.execute("CREATE TABLE settings (chave TEXT PRIMARY KEY NOT NULL, valor TEXT NOT NULL)")


def down(conexao: sqlite3.Connection) -> None:
    conexao.execute("DROP TABLE settings")
