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


@pytest.fixture(autouse=True)
def _sem_arquivo_de_log_do_alfred_no_logger_raiz() -> Iterator[None]:
    """`main()` liga o log em arquivo no logger raiz; não pode vazar para os outros testes."""
    import logging

    def limpar() -> None:
        raiz = logging.getLogger()
        for handler in list(raiz.handlers):
            if getattr(handler, "_marca", None) == "alfred-log-do-servidor":
                raiz.removeHandler(handler)
                handler.close()

    limpar()
    yield
    limpar()
