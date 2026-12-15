"""Banco SQLite local do Alfred, separado do banco do OpenJarvis.

A conexão fica em modo autocommit (`isolation_level=None`): cada comando é uma
transação própria, e o executor de migrações abre as transações explicitamente.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from alfred import config

NOME_BANCO = "alfred.sqlite"


def caminho_banco(pasta: Path | None = None) -> Path:
    """Caminho de `alfred.sqlite`, dentro de `pasta` ou da pasta de dados do Alfred."""
    base = pasta if pasta is not None else config.pasta_dados()
    return base / NOME_BANCO


def abrir(caminho: Path, *, entre_threads: bool = False) -> sqlite3.Connection:
    """Abre (e cria, se preciso) o banco em `caminho`, com a pasta-pai.

    `entre_threads=True` libera o uso da conexão por outras threads (quem usa é responsável
    por serializar o acesso); o padrão do SQLite recusa isso.
    """
    caminho.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(caminho, isolation_level=None, check_same_thread=not entre_threads)


def ler_settings(conexao: sqlite3.Connection) -> dict[str, str]:
    """Lê a tabela `settings`. Exige que a migração 0001 já tenha sido aplicada."""
    linhas = conexao.execute("SELECT chave, valor FROM settings ORDER BY chave").fetchall()
    return {chave: valor for chave, valor in linhas}


def gravar_setting(conexao: sqlite3.Connection, chave: str, valor: str) -> None:
    """Grava ou sobrescreve uma configuração na tabela `settings`."""
    conexao.execute(
        "INSERT INTO settings (chave, valor) VALUES (?, ?) "
        "ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor",
        (chave, valor),
    )


def apagar_setting(conexao: sqlite3.Connection, chave: str) -> None:
    """Apaga uma configuração da tabela `settings` (sem erro se ela não existir)."""
    conexao.execute("DELETE FROM settings WHERE chave = ?", (chave,))
