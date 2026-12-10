# -*- mode: python ; coding: utf-8 -*-
# Build no Windows: uv run pyinstaller jarbas.spec --noconfirm
# Sem segredos aqui: chaves ficam em variáveis de ambiente.

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

ROOT = Path(SPECPATH)

a = Analysis(
    [str(ROOT / "src" / "jarbas" / "__main__.py")],
    pathex=[str(ROOT / "src")],
    binaries=[],
    datas=[
        (str(ROOT / "src" / "jarbas" / "ui" / "qml"), "jarbas/ui/qml"),
        (str(ROOT / "specs" / "context.md"), "specs"),
        # Dados de pronúncia do espeak-ng usados pelas vozes Piper (pacote piper-tts, GPL-3.0).
        *collect_data_files("piper_tts"),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="jarbas",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="jarbas",
)
