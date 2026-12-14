"""Migração 0008: último resultado de cada automação, para mostrar o briefing no app.

Nota: o plano chamava esta migração de `0007_automation_result`, mas o número 0007 já é
dos rótulos do WhatsApp (F7-T04); por isso ela é 0008.
"""

from __future__ import annotations

import sqlite3


def up(conexao: sqlite3.Connection) -> None:
    conexao.execute("ALTER TABLE automacoes ADD COLUMN ultimo_resultado TEXT")


def down(conexao: sqlite3.Connection) -> None:
    conexao.execute("ALTER TABLE automacoes DROP COLUMN ultimo_resultado")
