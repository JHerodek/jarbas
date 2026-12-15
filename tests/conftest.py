"""Configuração comum dos testes."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from starlette.testclient import TestClient

HOST_LOCAL = "http://127.0.0.1:8765"


@pytest.fixture(autouse=True)
def _testclient_fala_como_o_proprio_computador(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """O app só aceita Host local (anti DNS rebinding); o TestClient usa "testserver" por padrão."""
    original = TestClient.__init__

    def iniciar(self: TestClient, app: Any, *args: Any, **kwargs: Any) -> None:
        if not args:
            kwargs.setdefault("base_url", HOST_LOCAL)
        original(self, app, *args, **kwargs)

    monkeypatch.setattr(TestClient, "__init__", iniciar)
    yield
