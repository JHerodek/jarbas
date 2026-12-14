"""Migração 0006: automações agendadas do Alfred (`automacoes`), desligadas por padrão."""

from __future__ import annotations

import sqlite3


def up(conexao: sqlite3.Connection) -> None:
    conexao.execute(
        """
        CREATE TABLE automacoes (
            id TEXT PRIMARY KEY,
            nome TEXT NOT NULL,
            funcao TEXT NOT NULL,
            horario TEXT NOT NULL,
            dias TEXT NOT NULL,
            ativa INTEGER NOT NULL DEFAULT 0 CHECK (ativa IN (0, 1)),
            proxima_execucao TEXT,
            ultima_execucao TEXT,
            ultimo_erro TEXT
        )
        """
    )


def down(conexao: sqlite3.Connection) -> None:
    conexao.execute("DROP TABLE automacoes")
