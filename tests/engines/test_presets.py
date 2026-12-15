"""Presets de motor: Gemini ativo, Claude desligado, troca só pela configuração."""

from types import SimpleNamespace
from typing import Any

import pytest
from openjarvis.core.types import Message, Role

from alfred.engines import (
    PRESETS,
    ErroChaveAusente,
    ErroPreset,
    criar_motor_nuvem,
    preparar_ambiente,
    resolver,
)

MODELO_ANTHROPIC = "claude-haiku-5-5"


class ClienteAnthropicFalso:
    """Imita `anthropic.Anthropic().messages.create`, sem rede."""

    def __init__(self) -> None:
        self.chamadas: list[dict[str, Any]] = []
        self.messages = SimpleNamespace(create=self._criar)

    def _criar(self, **kwargs: Any) -> Any:
        self.chamadas.append(kwargs)
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text="Resposta de teste.")],
            usage=SimpleNamespace(input_tokens=1, output_tokens=1),
            stop_reason="end_turn",
            model=kwargs.get("model"),
        )


def test_gemini_e_o_padrao_com_modelo_flash() -> None:
    assert PRESETS["gemini"].modelo_padrao == "gemini-flash-lite-latest"

    resolvido = resolver("gemini", ambiente={"GEMINI_API_KEY": " chave "})

    assert resolvido.nome == "gemini"
    assert resolvido.modelo == "gemini-flash-lite-latest"
    assert resolvido.chave == "chave"


def test_chave_pode_vir_da_tabela_settings() -> None:
    resolvido = resolver("gemini", ambiente={}, guardado={"GEMINI_API_KEY": "guardada"})
    assert resolvido.chave == "guardada"


def test_chave_ausente_gera_mensagem_em_portugues() -> None:
    with pytest.raises(ErroPreset, match="GEMINI_API_KEY"):
        resolver("gemini", ambiente={})


def test_resolver_sem_chave_levanta_erro_com_modelo() -> None:
    with pytest.raises(ErroChaveAusente) as erro:
        resolver("gemini", ambiente={})

    assert erro.value.nome == "gemini"
    assert erro.value.modelo == "gemini-flash-lite-latest"


def test_claude_fica_desligado_sem_modelo_liberado() -> None:
    assert PRESETS["claude"].modelo_padrao is None

    with pytest.raises(ErroPreset, match="ainda não foi liberado"):
        resolver("claude", ambiente={"ANTHROPIC_API_KEY": "x"})


def test_motor_desconhecido_e_recusado() -> None:
    with pytest.raises(ErroPreset, match="desconhecido"):
        resolver("outro", ambiente={})


def test_troca_para_claude_chama_motor_de_nuvem_com_modelo_anthropic(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    resolvido = resolver(
        "claude",
        modelo=MODELO_ANTHROPIC,
        ambiente={"ANTHROPIC_API_KEY": "chave-falsa"},
    )
    preparar_ambiente(resolvido)
    try:
        motor = criar_motor_nuvem()
        cliente = ClienteAnthropicFalso()
        motor._anthropic_client = cliente  # type: ignore[attr-defined]

        resposta = motor.generate(
            [Message(role=Role.USER, content="Oi")],
            model=resolvido.modelo,
        )

        assert cliente.chamadas, "o cliente Anthropic falso deveria ter sido chamado"
        assert cliente.chamadas[0]["model"] == MODELO_ANTHROPIC
        assert resposta["content"] == "Resposta de teste."
    finally:
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


def test_cliente_do_google_tem_limite_de_tempo(monkeypatch: pytest.MonkeyPatch) -> None:
    from alfred.engines.presets import TIMEOUT_GOOGLE_MS

    monkeypatch.setenv("GEMINI_API_KEY", "chave-falsa-so-para-teste")

    cliente = criar_motor_nuvem()._google_client  # type: ignore[attr-defined]

    assert cliente._api_client._http_options.timeout == TIMEOUT_GOOGLE_MS


def test_cliente_do_google_usa_a_api_v1beta_onde_os_modelos_latest_existem(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "chave-falsa-so-para-teste")

    cliente = criar_motor_nuvem()._google_client  # type: ignore[attr-defined]

    assert cliente._api_client._http_options.api_version == "v1beta"
