"""Testes das dependências de produção: Gemini (google-genai) e voz (faster-whisper).

Sem rede e sem chave real: a chave do Gemini é falsa e o cliente só é criado,
nunca usado para chamar a API.
"""

import pytest


def test_google_genai_importavel() -> None:
    from google import genai

    assert genai.Client is not None


def test_faster_whisper_importavel() -> None:
    from faster_whisper import WhisperModel

    assert WhisperModel is not None


def test_cloud_engine_cria_cliente_google_com_chave_falsa(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from openjarvis.engine.cloud import CloudEngine

    for nome in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(nome, raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "chave-falsa-para-teste")

    engine = CloudEngine()

    assert engine._google_client is not None
