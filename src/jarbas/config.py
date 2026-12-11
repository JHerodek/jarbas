"""Configuração do usuário e diretório de dados do Jarbas.

A configuração fica em `config.toml` dentro do diretório de dados, fora do repositório.
O caminho do diretório pode ser injetado, para que os testes usem `tmp_path`.
"""

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, cast
from urllib.parse import urlsplit

import platformdirs
import tomli_w

APP_NAME = "Jarbas"
CONFIG_FILENAME = "config.toml"

Engine = Literal["claude", "gemini", "gemma", "auto"]
ENGINES: tuple[Engine, ...] = ("claude", "gemini", "gemma", "auto")
# IA local pelo Foundry Local (F9-T13): apelido do modelo no catálogo do Foundry.
DEFAULT_LOCAL_MODEL = "qwen3-4b"
# Mensagens recentes da conversa que a IA local recebe (F9-T04): menos que isso perde contexto.
DEFAULT_LOCAL_HISTORY_MESSAGES = 12
MIN_LOCAL_HISTORY_MESSAGES = 2
_LOCAL_HOSTS = ("localhost", "127.0.0.1")

# Como a escuta começa: botão/atalho (padrão) ou palavra "Jarbas" (microfone sempre aberto).
VoiceActivation = Literal["push_to_talk", "wake_word"]
VOICE_ACTIVATIONS: tuple[VoiceActivation, ...] = ("push_to_talk", "wake_word")
# Tecla de push-to-talk: só teclas de função, que não digitam texto no chat.
TALK_KEYS: tuple[str, ...] = tuple(f"F{n}" for n in range(1, 13))
DEFAULT_TALK_KEY = "F4"
# Voz de fala: uma das vozes Piper (baixadas pelas configurações) ou a voz do Windows, que é
# também a reserva quando o modelo Piper escolhido ainda não foi baixado.
WINDOWS_VOICE = "windows"
TTS_VOICES: tuple[str, ...] = ("faber", "cadu", "jeff", "edresson", WINDOWS_VOICE)
DEFAULT_TTS_VOICE = "faber"
# Pomodoro (F5-T12): tempos em minutos e quantos focos vêm antes da pausa longa.
DEFAULT_POMODORO_FOCUS_MINUTES = 25
DEFAULT_POMODORO_SHORT_BREAK_MINUTES = 5
DEFAULT_POMODORO_LONG_BREAK_MINUTES = 15
DEFAULT_POMODORO_FOCUS_BEFORE_LONG_BREAK = 4
# Controle do PC (F8): desligado por padrão; sem ele nenhuma ferramenta da F8 é registrada.
DEFAULT_CONFIRM_TIMEOUT_SECONDS = 30
DEFAULT_SHELL_TIMEOUT_SECONDS = 60
# Apelidos de sites (F8-T03): "abra o <apelido>" abre o endereço. Só http e https.
DEFAULT_SITE_ALIASES: dict[str, str] = {
    "youtube": "https://www.youtube.com",
    "google": "https://www.google.com",
    "gmail": "https://mail.google.com",
    "outlook web": "https://outlook.office.com/mail",
    "teams web": "https://teams.microsoft.com",
}


class ConfigError(ValueError):
    """Configuração inválida no arquivo do usuário."""


def check_positive_int(label: str, value: object) -> int:
    """Número inteiro maior que zero. A mensagem já está em pt-BR para a tela."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError(f"{label}: use um número inteiro.")
    if value < 1:
        raise ConfigError(f"{label}: use um número maior que zero.")
    return value


def validate_local_url(url: str) -> str:
    """Vazio (descobrir pelo `foundry status`) ou `http(s)://localhost`/`127.0.0.1`.

    O servidor local roda no próprio PC: endereço remoto é rejeitado, para os dados não
    saírem da máquina.
    """
    if not url:
        return ""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or parts.hostname not in _LOCAL_HOSTS:
        raise ConfigError(
            "local_url deve apontar para localhost ou 127.0.0.1; endereço remoto não é aceito"
        )
    return url.rstrip("/")


def default_data_dir() -> Path:
    """Diretório de dados do usuário (no Windows, em AppData\\Local\\Jarbas)."""
    return Path(platformdirs.user_data_dir(APP_NAME, appauthor=False))


@dataclass
class Config:
    engine: Engine = "auto"
    # Desligado, o roteador nunca chama o Claude (ex.: rede que bloqueia a Anthropic).
    claude_enabled: bool = True
    allowed_folders: list[str] = field(default_factory=list)
    low_power: bool = False
    start_with_windows: bool = False
    # Id do modelo do Gemini: não é segredo, e não há padrão no código (defina nas configurações).
    gemini_model: str = ""
    # IA local: apelido do modelo no Foundry Local e endereço do servidor (vazio = descobrir).
    local_model: str = DEFAULT_LOCAL_MODEL
    local_url: str = ""
    local_history_messages: int = DEFAULT_LOCAL_HISTORY_MESSAGES
    voice_activation: VoiceActivation = "push_to_talk"
    talk_key: str = DEFAULT_TALK_KEY
    tts_voice: str = DEFAULT_TTS_VOICE
    pomodoro_focus_minutes: int = DEFAULT_POMODORO_FOCUS_MINUTES
    pomodoro_short_break_minutes: int = DEFAULT_POMODORO_SHORT_BREAK_MINUTES
    pomodoro_long_break_minutes: int = DEFAULT_POMODORO_LONG_BREAK_MINUTES
    pomodoro_focus_before_long_break: int = DEFAULT_POMODORO_FOCUS_BEFORE_LONG_BREAK
    desktop_control_enabled: bool = False
    shell_enabled: bool = False
    shell_timeout_seconds: int = DEFAULT_SHELL_TIMEOUT_SECONDS
    confirm_timeout_seconds: int = DEFAULT_CONFIRM_TIMEOUT_SECONDS
    site_aliases: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_SITE_ALIASES))

    def to_dict(self) -> dict[str, Any]:
        return {
            "engine": self.engine,
            "claude_enabled": self.claude_enabled,
            "allowed_folders": list(self.allowed_folders),
            "low_power": self.low_power,
            "start_with_windows": self.start_with_windows,
            "gemini_model": self.gemini_model,
            "local_model": self.local_model,
            "local_url": self.local_url,
            "local_history_messages": self.local_history_messages,
            "voice_activation": self.voice_activation,
            "talk_key": self.talk_key,
            "tts_voice": self.tts_voice,
            "pomodoro_focus_minutes": self.pomodoro_focus_minutes,
            "pomodoro_short_break_minutes": self.pomodoro_short_break_minutes,
            "pomodoro_long_break_minutes": self.pomodoro_long_break_minutes,
            "pomodoro_focus_before_long_break": self.pomodoro_focus_before_long_break,
            "desktop_control_enabled": self.desktop_control_enabled,
            "shell_enabled": self.shell_enabled,
            "shell_timeout_seconds": self.shell_timeout_seconds,
            "confirm_timeout_seconds": self.confirm_timeout_seconds,
            "site_aliases": dict(self.site_aliases),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Config":
        engine = data.get("engine", "auto")
        if engine not in ENGINES:
            raise ConfigError(f"engine inválido: {engine!r}; use um de {', '.join(ENGINES)}")

        folders = data.get("allowed_folders", [])
        if not isinstance(folders, list) or not all(isinstance(f, str) for f in folders):
            raise ConfigError("allowed_folders deve ser uma lista de textos")

        low_power = data.get("low_power", False)
        if not isinstance(low_power, bool):
            raise ConfigError("low_power deve ser verdadeiro ou falso")

        start_with_windows = data.get("start_with_windows", False)
        if not isinstance(start_with_windows, bool):
            raise ConfigError("start_with_windows deve ser verdadeiro ou falso")

        gemini_model = data.get("gemini_model", "")
        if not isinstance(gemini_model, str):
            raise ConfigError("gemini_model deve ser um texto")

        # `gemma_model` e `ollama_url` (Ollama, antes de F9-T13) são aceitos e ignorados.
        local_model = data.get("local_model", DEFAULT_LOCAL_MODEL)
        if not isinstance(local_model, str) or not local_model.strip():
            raise ConfigError("local_model deve ser um texto")

        local_url = data.get("local_url", "")
        if not isinstance(local_url, str):
            raise ConfigError("local_url deve ser um texto")
        local_url = validate_local_url(local_url)

        local_history_messages = data.get("local_history_messages", DEFAULT_LOCAL_HISTORY_MESSAGES)
        if isinstance(local_history_messages, bool) or not isinstance(local_history_messages, int):
            raise ConfigError("local_history_messages: use um número inteiro.")
        if local_history_messages < MIN_LOCAL_HISTORY_MESSAGES:
            raise ConfigError(
                f"local_history_messages: use pelo menos {MIN_LOCAL_HISTORY_MESSAGES} mensagens."
            )

        voice_activation = data.get("voice_activation", "push_to_talk")
        if voice_activation not in VOICE_ACTIVATIONS:
            raise ConfigError(
                f"voice_activation inválido: {voice_activation!r}; "
                f"use um de {', '.join(VOICE_ACTIVATIONS)}"
            )

        talk_key = data.get("talk_key", DEFAULT_TALK_KEY)
        if talk_key not in TALK_KEYS:
            raise ConfigError(f"talk_key inválida: {talk_key!r}; use uma tecla de F1 a F12")

        tts_voice = data.get("tts_voice", DEFAULT_TTS_VOICE)
        if tts_voice not in TTS_VOICES:
            raise ConfigError(
                f"tts_voice inválida: {tts_voice!r}; use uma de {', '.join(TTS_VOICES)}"
            )

        pomodoro = {
            "pomodoro_focus_minutes": (
                "Foco (minutos)",
                DEFAULT_POMODORO_FOCUS_MINUTES,
            ),
            "pomodoro_short_break_minutes": (
                "Pausa curta (minutos)",
                DEFAULT_POMODORO_SHORT_BREAK_MINUTES,
            ),
            "pomodoro_long_break_minutes": (
                "Pausa longa (minutos)",
                DEFAULT_POMODORO_LONG_BREAK_MINUTES,
            ),
            "pomodoro_focus_before_long_break": (
                "Focos até a pausa longa",
                DEFAULT_POMODORO_FOCUS_BEFORE_LONG_BREAK,
            ),
        }
        values = {
            key: check_positive_int(label, data.get(key, default))
            for key, (label, default) in pomodoro.items()
        }

        claude_enabled = data.get("claude_enabled", True)
        if not isinstance(claude_enabled, bool):
            raise ConfigError("claude_enabled deve ser verdadeiro ou falso")
        desktop_control_enabled = data.get("desktop_control_enabled", False)
        if not isinstance(desktop_control_enabled, bool):
            raise ConfigError("desktop_control_enabled deve ser verdadeiro ou falso")
        shell_enabled = data.get("shell_enabled", False)
        if not isinstance(shell_enabled, bool):
            raise ConfigError("shell_enabled deve ser verdadeiro ou falso")
        shell_timeout_seconds = check_positive_int(
            "Tempo limite do terminal (segundos)",
            data.get("shell_timeout_seconds", DEFAULT_SHELL_TIMEOUT_SECONDS),
        )
        confirm_timeout_seconds = check_positive_int(
            "Tempo para confirmar (segundos)",
            data.get("confirm_timeout_seconds", DEFAULT_CONFIRM_TIMEOUT_SECONDS),
        )

        site_aliases = data.get("site_aliases", DEFAULT_SITE_ALIASES)
        if not isinstance(site_aliases, dict) or not all(
            isinstance(alias, str) and isinstance(url, str) for alias, url in site_aliases.items()
        ):
            raise ConfigError("site_aliases deve ser uma tabela de apelido para endereço")
        for alias, url in site_aliases.items():
            if not url.lower().startswith(("http://", "https://")) or not urlsplit(url).hostname:
                raise ConfigError(f"site_aliases: o endereço de {alias!r} deve ser http ou https")

        return cls(
            engine=cast(Engine, engine),
            claude_enabled=claude_enabled,
            allowed_folders=list(folders),
            low_power=low_power,
            start_with_windows=start_with_windows,
            gemini_model=gemini_model,
            local_model=local_model.strip(),
            local_url=local_url,
            local_history_messages=local_history_messages,
            voice_activation=cast(VoiceActivation, voice_activation),
            talk_key=talk_key,
            tts_voice=tts_voice,
            desktop_control_enabled=desktop_control_enabled,
            shell_enabled=shell_enabled,
            shell_timeout_seconds=shell_timeout_seconds,
            confirm_timeout_seconds=confirm_timeout_seconds,
            site_aliases=dict(site_aliases),
            **values,
        )


class ConfigStore:
    """Lê e grava `config.toml` no diretório de dados informado."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = data_dir if data_dir is not None else default_data_dir()

    @property
    def path(self) -> Path:
        return self.data_dir / CONFIG_FILENAME

    def load(self) -> Config:
        """Devolve a configuração; se o arquivo não existir, cria-o com os padrões."""
        if not self.path.exists():
            config = Config()
            self.save(config)
            return config

        try:
            data = tomllib.loads(self.path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(f"config.toml com erro de sintaxe: {exc}") from exc
        return Config.from_dict(data)

    def save(self, config: Config) -> None:
        """Grava a configuração de forma atômica (arquivo temporário e troca)."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = self.path.with_suffix(".toml.tmp")
        tmp_path.write_text(tomli_w.dumps(config.to_dict()), encoding="utf-8")
        os.replace(tmp_path, self.path)
