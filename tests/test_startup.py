from pathlib import Path

import pytest

from jarbas.startup import disable, enable, is_enabled, shortcut_path


def test_enable_creates_shortcut_that_opens_the_executable(tmp_path: Path) -> None:
    startup = tmp_path / "Inicializar"
    exe = tmp_path / "dist" / "jarbas" / "jarbas.exe"

    path = enable(startup, exe)

    assert path == shortcut_path(startup)
    assert is_enabled(startup)
    assert str(exe) in path.read_text(encoding="utf-8")


def test_disable_removes_shortcut(tmp_path: Path) -> None:
    startup = tmp_path / "Inicializar"
    enable(startup, tmp_path / "jarbas.exe")

    assert disable(startup) is True
    assert not is_enabled(startup)
    assert disable(startup) is False


def test_enable_rejects_quotes_in_path(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        enable(tmp_path, Path('C:/"ruim"/jarbas.exe'))
