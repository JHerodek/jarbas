"""Executor de migrações numeradas e reversíveis.

Cada migração é um módulo em `alfred/storage/migrations/` com nome `NNNN_slug.py`
e duas funções: `up(conexao)` e `down(conexao)`. Cada migração roda numa transação
própria; se `up` falhar, nada dela fica no banco e a versão não é registrada.
"""

from __future__ import annotations

import importlib
import pkgutil
import re
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from typing import Protocol, cast

PACOTE_MIGRACOES = "alfred.storage.migrations"
_PADRAO_NOME = re.compile(r"^(\d{4})_([a-z0-9_]+)$")
_TABELA_VERSAO = (
    "CREATE TABLE IF NOT EXISTS schema_version ("
    "versao INTEGER PRIMARY KEY NOT NULL, "
    "nome TEXT NOT NULL, "
    "aplicada_em TEXT NOT NULL)"
)


class ModuloMigracao(Protocol):
    """Interface que cada arquivo de migração precisa cumprir."""

    def up(self, conexao: sqlite3.Connection) -> None: ...

    def down(self, conexao: sqlite3.Connection) -> None: ...


@dataclass(frozen=True)
class Migracao:
    """Uma migração descoberta: número, nome e módulo."""

    versao: int
    nome: str
    modulo: ModuloMigracao


def descobrir_migracoes() -> list[Migracao]:
    """Lista as migrações do pacote, em ordem de versão. Número repetido é erro."""
    pacote = importlib.import_module(PACOTE_MIGRACOES)
    encontradas: list[Migracao] = []
    for info in pkgutil.iter_modules(pacote.__path__):
        casamento = _PADRAO_NOME.match(info.name)
        if casamento is None:
            continue
        modulo = cast(
            ModuloMigracao,
            importlib.import_module(f"{PACOTE_MIGRACOES}.{info.name}"),
        )
        encontradas.append(Migracao(int(casamento.group(1)), casamento.group(2), modulo))
    encontradas.sort(key=lambda migracao: migracao.versao)
    versoes = [migracao.versao for migracao in encontradas]
    if len(set(versoes)) != len(versoes):
        raise ValueError("Há duas migrações com o mesmo número.")
    return encontradas


def versao_atual(conexao: sqlite3.Connection) -> int:
    """Versão do esquema aplicada (0 se nenhuma migração rodou)."""
    conexao.execute(_TABELA_VERSAO)
    linha = conexao.execute("SELECT COALESCE(MAX(versao), 0) FROM schema_version").fetchone()
    return int(linha[0])


def migrar(conexao: sqlite3.Connection, alvo: int | None = None) -> list[int]:
    """Aplica as migrações pendentes, até `alvo` se informado. Devolve as versões aplicadas."""
    atual = versao_atual(conexao)
    aplicadas: list[int] = []
    for migracao in descobrir_migracoes():
        if migracao.versao <= atual:
            continue
        if alvo is not None and migracao.versao > alvo:
            break
        _em_transacao(conexao, partial(_aplicar, conexao, migracao))
        aplicadas.append(migracao.versao)
    return aplicadas


def reverter(conexao: sqlite3.Connection, alvo: int = 0) -> list[int]:
    """Desfaz migrações aplicadas acima de `alvo`, da mais nova para a mais antiga."""
    if alvo < 0:
        raise ValueError("A versão alvo não pode ser negativa.")
    atual = versao_atual(conexao)
    candidatas = sorted(
        (migracao for migracao in descobrir_migracoes() if alvo < migracao.versao <= atual),
        key=lambda migracao: migracao.versao,
        reverse=True,
    )
    revertidas: list[int] = []
    for migracao in candidatas:
        _em_transacao(conexao, partial(_desfazer, conexao, migracao))
        revertidas.append(migracao.versao)
    return revertidas


def _aplicar(conexao: sqlite3.Connection, migracao: Migracao) -> None:
    migracao.modulo.up(conexao)
    conexao.execute(
        "INSERT INTO schema_version (versao, nome, aplicada_em) VALUES (?, ?, ?)",
        (migracao.versao, migracao.nome, _agora()),
    )


def _desfazer(conexao: sqlite3.Connection, migracao: Migracao) -> None:
    migracao.modulo.down(conexao)
    conexao.execute("DELETE FROM schema_version WHERE versao = ?", (migracao.versao,))


def _em_transacao(conexao: sqlite3.Connection, funcao: Callable[[], None]) -> None:
    conexao.execute("BEGIN")
    try:
        funcao()
    except BaseException:
        conexao.execute("ROLLBACK")
        raise
    conexao.execute("COMMIT")


def _agora() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
