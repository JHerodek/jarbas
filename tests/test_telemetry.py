"""Testes da telemetria (F6-T08): leituras injetadas, sem tempo real nem sensores reais."""

from __future__ import annotations

import itertools
from collections.abc import Iterator, Sequence
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openjarvis.core.types import Message
from openjarvis.engine._stubs import InferenceEngine

from alfred.app import construir_app
from alfred.chat import TurnoChat, conversar
from alfred.servicos import Servicos
from alfred.telemetry import (
    MedicaoResposta,
    Recursos,
    Telemetria,
    coletar_recursos,
    temperatura_c,
)
from alfred.tools.confirm import PortaoConfirmacao


class Relogio:
    def __init__(self) -> None:
        self.agora = 100.0

    def __call__(self) -> float:
        return self.agora


def _memoria(percent: float, used: int, total: int) -> SimpleNamespace:
    return SimpleNamespace(percent=percent, used=used, total=total)


def test_coletar_recursos_usa_leituras_injetadas() -> None:
    recursos = coletar_recursos(
        cpu=lambda: 37.5,
        memoria=lambda: _memoria(50.0, 4 * 1024 * 1024 * 1024, 8 * 1024 * 1024 * 1024),
        temperatura=lambda: 61.0,
    )

    assert recursos == Recursos(
        cpu_percentual=37.5,
        ram_percentual=50.0,
        ram_usada_mb=4096.0,
        ram_total_mb=8192.0,
        temperatura_c=61.0,
    )


def test_temperatura_none_quando_sistema_nao_expoe_sensores(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def sem_suporte() -> None:
        raise AttributeError("sensors_temperatures")

    monkeypatch.setattr("alfred.telemetry.psutil.sensors_temperatures", sem_suporte, raising=False)

    assert temperatura_c() is None


def test_temperatura_pega_a_maior_leitura(monkeypatch: pytest.MonkeyPatch) -> None:
    leituras = {
        "coretemp": [SimpleNamespace(current=55.0), SimpleNamespace(current=70.5)],
        "acpi": [SimpleNamespace(current=0.0)],
    }
    monkeypatch.setattr(
        "alfred.telemetry.psutil.sensors_temperatures", lambda: leituras, raising=False
    )

    assert temperatura_c() == 70.5


def test_tokens_por_segundo_e_latencia_da_resposta() -> None:
    medicao = MedicaoResposta(motor="gemini", inicio=0.0, primeiro_token=0.5, fim=2.5, tokens=20)

    assert medicao.latencia_primeiro_token_ms() == 500.0
    assert medicao.tokens_por_segundo() == 10.0


def test_medicao_sem_dados_suficientes_devolve_none() -> None:
    assert MedicaoResposta(motor="x", inicio=0.0).latencia_primeiro_token_ms() is None
    assert MedicaoResposta(motor="x", inicio=0.0, primeiro_token=1.0).tokens_por_segundo() is None
    sem_tempo = MedicaoResposta(motor="x", inicio=0.0, primeiro_token=2.0, fim=2.0, tokens=5)
    assert sem_tempo.tokens_por_segundo() is None


def test_telemetria_registra_resposta_e_ferramentas() -> None:
    relogio = Relogio()
    telemetria = Telemetria(relogio=relogio)
    recursos = Recursos(10.0, 20.0, 1.0, 2.0, None)

    telemetria.iniciar_resposta("foundry")
    relogio.agora = 100.2
    telemetria.primeiro_token()
    relogio.agora = 100.3
    telemetria.primeiro_token()  # só o primeiro conta
    telemetria.contar_tokens(3)
    telemetria.contar_tokens(0)  # ignorado
    relogio.agora = 101.2
    telemetria.concluir_resposta()
    telemetria.ferramenta_iniciada("criar_relatorio")
    telemetria.ferramenta_iniciada("abrir_claude")
    telemetria.ferramenta_encerrada("abrir_claude")

    foto = telemetria.instantaneo(recursos)

    assert foto["motor"] == "foundry"
    assert foto["latencia_primeiro_token_ms"] == 200.0
    assert foto["tokens_por_segundo"] == 3.0
    assert foto["ferramentas_em_uso"] == ["criar_relatorio"]
    assert foto["cpu_percentual"] == 10.0
    assert foto["temperatura_c"] is None


def test_instantaneo_sem_resposta_tem_campos_vazios() -> None:
    foto = Telemetria().instantaneo(Recursos(0.0, 0.0, 0.0, 0.0, None))

    assert foto["motor"] is None
    assert foto["tokens_por_segundo"] is None
    assert foto["latencia_primeiro_token_ms"] is None
    assert foto["ferramentas_em_uso"] == []


def test_concluir_sem_resposta_iniciada_nao_quebra() -> None:
    telemetria = Telemetria(relogio=Relogio())
    telemetria.primeiro_token()
    telemetria.contar_tokens(5)
    telemetria.concluir_resposta()

    assert telemetria.instantaneo(Recursos(0.0, 0.0, 0.0, 0.0, None))["motor"] is None


# --- F7-T08: telemetria ligada ao chat e à rota /alfred/telemetria (CA-16) ---


ORIGEM_PROPRIA = "http://127.0.0.1:8765"


class MotorComUso(InferenceEngine):  # type: ignore[misc]
    """Motor falso que informa uso de tokens, como o OpenAI-compatível faz."""

    engine_id = "com-uso"

    def __init__(self, tokens_saida: int) -> None:
        self._tokens_saida = tokens_saida

    def generate(self, messages: Sequence[Message], *, model: str, **kwargs: Any) -> dict[str, Any]:
        return {
            "content": "Resposta pronta.",
            "usage": {"prompt_tokens": 3, "completion_tokens": self._tokens_saida},
            "motor": "falso",
        }

    async def stream(self, messages: Sequence[Message], *, model: str, **kwargs: Any) -> Any:
        yield "Resposta pronta."

    def list_models(self) -> list[str]:
        return ["modelo"]

    def health(self) -> bool:
        return True


def _relogio_de_passos(passo: float) -> Iterator[float]:
    return itertools.count(0.0, passo)


def test_chat_sem_streaming_mede_vazao_da_resposta_inteira_e_latencia() -> None:
    # Relógio de 0,5 s por leitura: início 0,0 · primeiro retorno do motor 0,5 · fim 1,0.
    tempo = _relogio_de_passos(0.5)
    telemetria = Telemetria(relogio=lambda: next(tempo))

    conversar(
        [TurnoChat("user", "Oi")],
        motor=MotorComUso(tokens_saida=12),
        modelo="modelo",
        portao=PortaoConfirmacao({}),
        telemetria=telemetria,
    )

    foto = telemetria.instantaneo(Recursos(1.0, 2.0, 3.0, 4.0, None))
    assert foto["latencia_primeiro_token_ms"] == 500.0
    assert foto["tokens_por_segundo"] == 12.0
    assert foto["ferramentas_em_uso"] == []


def test_rota_telemetria_devolve_recursos_e_resposta_do_chat(tmp_path: Any) -> None:
    servicos = Servicos(tmp_path)
    app = construir_app(motor=MotorComUso(tokens_saida=5), modelo="modelo", servicos=servicos)
    cliente = TestClient(app)

    antes = cliente.get("/alfred/telemetria")
    cliente.post(
        "/alfred/chat",
        json={"mensagens": [{"papel": "user", "texto": "Oi"}]},
    )
    depois = cliente.get("/alfred/telemetria")

    assert antes.status_code == 200
    corpo = depois.json()
    assert {"cpu_percentual", "ram_percentual", "ram_usada_mb", "ram_total_mb"} <= corpo.keys()
    assert corpo["latencia_primeiro_token_ms"] is not None
    assert corpo["ferramentas_em_uso"] == []


def test_rota_telemetria_recusa_outra_origem(tmp_path: Any) -> None:
    app = construir_app(
        motor=MotorComUso(tokens_saida=1), modelo="modelo", servicos=Servicos(tmp_path)
    )

    resposta = TestClient(app).get("/alfred/telemetria", headers={"Origin": "http://site.exemplo"})

    assert resposta.status_code == 403
