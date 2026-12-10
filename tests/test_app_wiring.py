from pathlib import Path

from jarbas.app import build_engine
from jarbas.config import Config
from jarbas.engines.claude import ClaudeEngine
from jarbas.engines.gemini import GeminiEngine
from jarbas.engines.router import EngineRouter


def test_motor_reserva_recebe_modelo_e_chave(tmp_path: Path) -> None:
    config = Config(allowed_folders=[str(tmp_path)], gemini_model="modelo-de-teste")

    engine = build_engine(config, "persona", "chave-de-teste")

    assert isinstance(engine, EngineRouter)
    assert isinstance(engine.fallback, GeminiEngine)
    assert engine.fallback.model == "modelo-de-teste"
    assert engine.fallback._api_key == "chave-de-teste"


def test_claude_recebe_a_primeira_pasta_permitida(tmp_path: Path) -> None:
    config = Config(allowed_folders=[str(tmp_path)])

    engine = build_engine(config, "persona", None)

    assert isinstance(engine.primary, ClaudeEngine)
    assert engine.primary.folders == (tmp_path.resolve(),)
