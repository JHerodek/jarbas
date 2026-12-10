"""Iniciar com o Windows: atalho na pasta Inicializar do usuário.

Usa só a pasta do perfil do usuário; não toca o registro nem o agendador do sistema.
O atalho é um arquivo `.cmd` que abre o executável, o que dispensa COM e pywin32.
As pastas são injetáveis para testes.
"""

import os
from pathlib import Path

SHORTCUT_NAME = "Jarbas.cmd"


def default_startup_dir() -> Path:
    """Pasta Inicializar do usuário atual."""
    appdata = os.environ.get("APPDATA")
    base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
    return base / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"


def shortcut_path(startup_dir: Path) -> Path:
    return startup_dir / SHORTCUT_NAME


def is_enabled(startup_dir: Path) -> bool:
    return shortcut_path(startup_dir).is_file()


def enable(startup_dir: Path, executable: Path) -> Path:
    """Cria (ou atualiza) o atalho que abre `executable` ao iniciar o Windows."""
    target = str(executable)
    if '"' in target or "\n" in target or "\r" in target:
        raise ValueError("caminho do executável com caracteres não permitidos")
    startup_dir.mkdir(parents=True, exist_ok=True)
    path = shortcut_path(startup_dir)
    path.write_text(f'@echo off\r\nstart "" "{target}"\r\n', encoding="utf-8")
    return path


def disable(startup_dir: Path) -> bool:
    """Remove o atalho. Devolve False se ele já não existia."""
    path = shortcut_path(startup_dir)
    if not path.is_file():
        return False
    path.unlink()
    return True
