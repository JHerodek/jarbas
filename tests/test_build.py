import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.windows
def test_pyinstaller_build_produces_runnable_exe() -> None:
    subprocess.run(
        [sys.executable, "-m", "PyInstaller", "jarbas.spec", "--noconfirm"],
        cwd=ROOT,
        check=True,
    )
    exe = ROOT / "dist" / "jarbas" / "jarbas.exe"

    assert exe.is_file()
    result = subprocess.run([str(exe), "--version"], capture_output=True, text=True, check=True)
    assert result.stdout.strip().startswith("jarbas ")
