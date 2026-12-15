"""Anti DNS rebinding: o app só atende pedidos cujo Host é o próprio computador."""

from __future__ import annotations

import pytest
from starlette.testclient import TestClient

from alfred.app import construir_app
from alfred.engines.presets import MotorResolvido


class MotorFalso:
    engine_id = "falso"

    def health(self) -> bool:
        return True

    def list_models(self) -> list[str]:
        return []


@pytest.fixture
def app():  # type: ignore[no-untyped-def]
    return construir_app(motor=MotorFalso(), modelo="m", nome_motor="falso")  # type: ignore[arg-type]


@pytest.mark.parametrize("host", ["127.0.0.1:8765", "localhost:8765", "localhost"])
def test_host_local_passa(app, host: str) -> None:  # type: ignore[no-untyped-def]
    cliente = TestClient(app, base_url=f"http://{host}")
    assert cliente.get("/alfred/motor").status_code == 200


@pytest.mark.parametrize("host", ["atacante.example:8765", "evil.test", "127.0.0.1.evil.test:8765"])
def test_host_de_outro_site_e_recusado(app, host: str) -> None:  # type: ignore[no-untyped-def]
    cliente = TestClient(app, base_url=f"http://{host}")
    assert cliente.get("/alfred/motor").status_code == 400


def test_a_chave_nao_aparece_no_repr_do_motor_resolvido() -> None:
    motor = MotorResolvido("gemini", "m", "GEMINI_API_KEY", "segredo-1234567890")
    assert "segredo" not in repr(motor)
