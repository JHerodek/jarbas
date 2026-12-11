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


def test_gemma_is_an_accepted_engine(tmp_path: Path) -> None:
    (tmp_path / "config.toml").write_text('engine = "gemma"\n', encoding="utf-8")

    assert ConfigStore(tmp_path).load().engine == "gemma"


def test_ia_local_padrao_e_qwen3_com_endereco_descoberto(tmp_path: Path) -> None:
    config = ConfigStore(tmp_path).load()

    assert config.local_model == "qwen3-4b"
    assert config.local_url == ""


def test_ia_local_round_trip(tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    store.save(Config(engine="gemma", local_model="phi-4-mini", local_url="http://127.0.0.1:56379"))

    loaded = store.load()

    assert loaded.local_model == "phi-4-mini"
    assert loaded.local_url == "http://127.0.0.1:56379"


def test_chaves_antigas_do_ollama_sao_ignoradas(tmp_path: Path) -> None:
    (tmp_path / "config.toml").write_text(
        'gemma_model = "gemma4:e4b"\nollama_url = "http://localhost:11434"\n', encoding="utf-8"
    )

    loaded = ConfigStore(tmp_path).load()

    assert loaded.local_model == "qwen3-4b"
    assert "gemma_model" not in loaded.to_dict()


@pytest.mark.parametrize(
    "content",
    [
        'local_url = "http://192.168.0.10:11434"\n',
        'local_url = "https://foundry.example.com"\n',
        'local_url = "ftp://localhost:11434"\n',
        "local_model = 4\n",
        'local_model = "  "\n',
    ],
)
def test_remote_or_invalid_gemma_settings_are_rejected(tmp_path: Path, content: str) -> None:
    (tmp_path / "config.toml").write_text(content, encoding="utf-8")

    with pytest.raises(ConfigError):
        ConfigStore(tmp_path).load()


def test_voice_defaults_are_push_to_talk_on_f4(tmp_path: Path) -> None:
    config = ConfigStore(tmp_path).load()
    assert config.voice_activation == "push_to_talk"
    assert config.talk_key == "F4"
    assert config.tts_voice == "faber"


def test_voice_settings_round_trip(tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    store.save(Config(voice_activation="wake_word", talk_key="F9", tts_voice="windows"))

    loaded = store.load()

    assert loaded.voice_activation == "wake_word"
    assert loaded.talk_key == "F9"
    assert loaded.tts_voice == "windows"


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"voice_activation": "sempre"}, "voice_activation"),
        ({"talk_key": "A"}, "talk_key"),
        ({"talk_key": "F13"}, "talk_key"),
        ({"tts_voice": "outra"}, "tts_voice"),
    ],
)
def test_invalid_voice_settings_are_rejected(data: dict[str, str], message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        Config.from_dict(data)


def test_tempos_do_pomodoro_sao_lidos_e_gravados(tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    config = store.load()
    assert (
        config.pomodoro_focus_minutes,
        config.pomodoro_short_break_minutes,
        config.pomodoro_long_break_minutes,
        config.pomodoro_focus_before_long_break,
    ) == (25, 5, 15, 4)

    config.pomodoro_focus_minutes = 40
    config.pomodoro_focus_before_long_break = 3
    store.save(config)

    reloaded = ConfigStore(tmp_path).load()
    assert reloaded.pomodoro_focus_minutes == 40
    assert reloaded.pomodoro_focus_before_long_break == 3


@pytest.mark.parametrize("valor", ["0", "-5", '"dez"', "true", "2.5"])
def test_tempo_do_pomodoro_invalido_e_recusado(tmp_path: Path, valor: str) -> None:
    (tmp_path / "config.toml").write_text(f"pomodoro_focus_minutes = {valor}\n", encoding="utf-8")

    with pytest.raises(ConfigError, match="pomodoro_focus_minutes|Foco"):
        ConfigStore(tmp_path).load()


def test_controle_do_pc_comeca_desligado_e_com_30_segundos(tmp_path: Path) -> None:
    config = ConfigStore(tmp_path).load()

    assert config.desktop_control_enabled is False
    assert config.confirm_timeout_seconds == 30


def test_controle_do_pc_aceita_valores_do_usuario(tmp_path: Path) -> None:
    (tmp_path / "config.toml").write_text(
        "desktop_control_enabled = true\nconfirm_timeout_seconds = 45\n", encoding="utf-8"
    )

    config = ConfigStore(tmp_path).load()

    assert config.desktop_control_enabled is True
    assert config.confirm_timeout_seconds == 45


def test_tempo_de_confirmacao_invalido_e_recusado(tmp_path: Path) -> None:
    (tmp_path / "config.toml").write_text("confirm_timeout_seconds = 0\n", encoding="utf-8")

    with pytest.raises(ConfigError, match="maior que zero"):
        ConfigStore(tmp_path).load()


def test_site_aliases_padrao_e_lidos_do_arquivo(tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    assert store.load().site_aliases["youtube"] == "https://www.youtube.com"

    store.path.write_text(
        '[site_aliases]\n"meu banco" = "https://banco.exemplo.com.br"\n', encoding="utf-8"
    )
    assert store.load().site_aliases == {"meu banco": "https://banco.exemplo.com.br"}


def test_site_alias_com_esquema_perigoso_e_rejeitado(tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    store.path.write_text('[site_aliases]\nx = "file:///etc/passwd"\n', encoding="utf-8")

    with pytest.raises(ConfigError, match="http ou https"):
        store.load()


def test_claude_vem_ligado_e_pode_ser_desligado(tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    config = store.load()
    assert config.claude_enabled is True

    config.claude_enabled = False
    store.save(config)

    assert store.load().claude_enabled is False


def test_claude_enabled_invalido_e_recusado(tmp_path: Path) -> None:
    (tmp_path / "config.toml").write_text('claude_enabled = "não"\n', encoding="utf-8")

    with pytest.raises(ConfigError, match="claude_enabled"):
        ConfigStore(tmp_path).load()


def test_terminal_vem_desligado_e_valida_campos() -> None:
    config = Config.from_dict({})
    assert config.shell_enabled is False
    assert config.shell_timeout_seconds == 60
    loaded = Config.from_dict({"shell_enabled": True, "shell_timeout_seconds": 30})
    assert loaded.to_dict()["shell_enabled"] is True
    assert loaded.shell_timeout_seconds == 30
    with pytest.raises(ConfigError):
        Config.from_dict({"shell_enabled": "sim"})
    with pytest.raises(ConfigError):
        Config.from_dict({"shell_timeout_seconds": 0})


def test_historico_da_ia_local_padrao_12_e_gravado(tmp_path: Path) -> None:
    store = ConfigStore(tmp_path)
    assert store.load().local_history_messages == 12

    store.save(Config(local_history_messages=6))

    assert store.load().local_history_messages == 6


@pytest.mark.parametrize(
    "content",
    [
        "local_history_messages = 1\n",
        "local_history_messages = 0\n",
        'local_history_messages = "doze"\n',
        "local_history_messages = true\n",
    ],
)
def test_historico_invalido_e_recusado_em_portugues(tmp_path: Path, content: str) -> None:
    (tmp_path / "config.toml").write_text(content, encoding="utf-8")

    with pytest.raises(ConfigError, match="local_history_messages"):
        ConfigStore(tmp_path).load()
