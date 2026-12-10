from pathlib import Path

import pytest

from jarbas.app import build_engine
from jarbas.config import Config
from jarbas.engines.claude import ClaudeEngine
from jarbas.engines.gemini import GEMINI_API_KEY_ENV, GeminiEngine
from jarbas.engines.router import EngineRouter


def test_chave_do_gemini_sai_do_ambiente_e_vai_ao_motor_reserva(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv(GEMINI_API_KEY_ENV, "chave-de-teste")
    config = Config(allowed_folders=[str(tmp_path)])

    engine = build_engine(config, "persona")

    import os

    assert GEMINI_API_KEY_ENV not in os.environ
    assert isinstance(engine, EngineRouter)
    assert isinstance(engine.fallback, GeminiEngine)
    assert engine.fallback._api_key == "chave-de-teste"


def test_claude_recebe_a_primeira_pasta_permitida(tmp_path: Path) -> None:
    config = Config(allowed_folders=[str(tmp_path)])

    engine = build_engine(config, "persona")

    assert isinstance(engine.primary, ClaudeEngine)
    assert engine.primary.folders == (tmp_path.resolve(),)
