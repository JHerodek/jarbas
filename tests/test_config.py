from pathlib import Path

import pytest

from jarbas.config import Config, ConfigError, ConfigStore


def test_first_load_creates_defaults(tmp_path: Path) -> None:
    store = ConfigStore(tmp_path / "Jarbas")

    config = store.load()

    assert config == Config(engine="auto", allowed_folders=[], low_power=False)
    assert store.path.is_file()
    assert store.path.parent.is_dir()


def test_save_then_load_round_trip(tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    config = Config(
        engine="gemini",
        allowed_folders=[str(tmp_path / "docs")],
        low_power=True,
    )

    store.save(config)

    assert store.load() == config
    assert not (tmp_path / "config.toml.tmp").exists()


def test_load_reads_existing_file(tmp_path: Path) -> None:
    (tmp_path / "config.toml").write_text(
        'engine = "claude"\nallowed_folders = ["C:/Trabalho"]\nlow_power = true\n',
        encoding="utf-8",
    )

    config = ConfigStore(tmp_path).load()

    assert config.engine == "claude"
    assert config.allowed_folders == ["C:/Trabalho"]
    assert config.low_power is True


def test_start_with_windows_defaults_to_off(tmp_path: Path) -> None:
    assert ConfigStore(tmp_path).load().start_with_windows is False


def test_start_with_windows_round_trip(tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    store.save(Config(start_with_windows=True))

    assert store.load().start_with_windows is True


def test_missing_keys_use_defaults(tmp_path: Path) -> None:
    (tmp_path / "config.toml").write_text('engine = "claude"\n', encoding="utf-8")

    config = ConfigStore(tmp_path).load()

    assert config == Config(engine="claude")


@pytest.mark.parametrize(
    "content",
    [
        'engine = "openai"\n',
        'allowed_folders = "C:/Trabalho"\n',
        "allowed_folders = [1, 2]\n",
        'low_power = "sim"\n',
        "engine = [\n",
    ],
)
def test_invalid_values_are_rejected(tmp_path: Path, content: str) -> None:
    (tmp_path / "config.toml").write_text(content, encoding="utf-8")

    with pytest.raises(ConfigError):
        ConfigStore(tmp_path).load()
