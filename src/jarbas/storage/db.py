"""Conexão SQLite e executor de migrações com tabela de versão.

Cada migração roda numa transação: se um passo falhar, nada é aplicado e a
versão não muda.
"""

import importlib
import pkgutil
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, cast

from jarbas.storage import migrations as migrations_package

_MIGRATION_NAME = re.compile(r"^(\d{4})_[a-z0-9_]+$")


class MigrationModule(Protocol):
    def up(self, conn: sqlite3.Connection) -> None: ...

    def down(self, conn: sqlite3.Connection) -> None: ...


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    module: MigrationModule


class MigrationError(RuntimeError):
    """Migração com números repetidos ou alvo de versão inválido."""


def discover_migrations() -> list[Migration]:
    """Lista as migrações do pacote, em ordem de versão."""
    found: list[Migration] = []
    for info in pkgutil.iter_modules(migrations_package.__path__):
        match = _MIGRATION_NAME.match(info.name)
        if match is None:
            continue
        module = importlib.import_module(f"{migrations_package.__name__}.{info.name}")
        found.append(
            Migration(
                version=int(match.group(1)),
                name=info.name,
                module=cast(MigrationModule, module),
            )
        )
    found.sort(key=lambda m: m.version)
    versions = [m.version for m in found]
    if len(set(versions)) != len(versions):
        raise MigrationError("números de migração repetidos")
    return found


class Database:
    """Banco SQLite do Jarbas. O caminho é injetado: testes usam `tmp_path`."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path, isolation_level=None)
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)")
        return conn

    @staticmethod
    def current_version(conn: sqlite3.Connection) -> int:
        row = conn.execute("SELECT COALESCE(MAX(version), 0) FROM schema_version").fetchone()
        return int(row[0])

    def upgrade(self, conn: sqlite3.Connection, target: int | None = None) -> int:
        """Aplica migrações pendentes até `target` (padrão: a mais recente)."""
        migrations = discover_migrations()
        head = migrations[-1].version if migrations else 0
        goal = head if target is None else target
        if goal > head:
            raise MigrationError(f"alvo {goal} acima da última migração ({head})")
        current = self.current_version(conn)
        for migration in migrations:
            if current < migration.version <= goal:
                _apply(conn, migration, up=True)
        return self.current_version(conn)

    def downgrade(self, conn: sqlite3.Connection, target: int = 0) -> int:
        """Desfaz migrações aplicadas até `target`, da mais recente para a mais antiga."""
        current = self.current_version(conn)
        for migration in reversed(discover_migrations()):
            if target < migration.version <= current:
                _apply(conn, migration, up=False)
        return self.current_version(conn)


def _apply(conn: sqlite3.Connection, migration: Migration, up: bool) -> None:
    """Roda `up` ou `down` da migração e ajusta a versão, tudo numa transação."""
    conn.execute("BEGIN")
    try:
        if up:
            migration.module.up(conn)
            conn.execute("INSERT INTO schema_version (version) VALUES (?)", (migration.version,))
        else:
            migration.module.down(conn)
            conn.execute("DELETE FROM schema_version WHERE version = ?", (migration.version,))
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")
