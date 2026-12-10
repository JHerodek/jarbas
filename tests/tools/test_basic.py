from datetime import datetime

import pytest

from jarbas.tools.basic import build_basic_tools
from jarbas.tools.registry import ToolError, ToolRegistry


def test_get_time_usa_o_relogio_injetado() -> None:
    registry = build_basic_tools(ToolRegistry(), now=lambda: datetime(2026, 12, 10, 14, 5))

    assert registry.call("get_time", {}) == "14:05"


def test_open_app_abre_app_permitido_sem_shell() -> None:
    launched: list[list[str]] = []
    registry = build_basic_tools(
        ToolRegistry(),
        apps={"bloco de notas": "C:/Apps/notas.exe"},
        launch=lambda argv: launched.append(argv),
    )

    result = registry.call("open_app", {"name": "bloco de notas"})

    assert result == "bloco de notas aberto."
    assert launched == [["C:/Apps/notas.exe"]]


def test_open_app_recusa_app_fora_da_lista() -> None:
    launched: list[list[str]] = []
    registry = build_basic_tools(
        ToolRegistry(),
        apps={"notas": "C:/Apps/notas.exe"},
        launch=lambda argv: launched.append(argv),
    )

    with pytest.raises(ToolError, match="não permitido"):
        registry.call("open_app", {"name": "cmd"})

    assert launched == []


def test_open_app_trata_metacaracteres_como_nome_comum() -> None:
    launched: list[list[str]] = []
    registry = build_basic_tools(
        ToolRegistry(),
        apps={"notas": "C:/Apps/notas.exe"},
        launch=lambda argv: launched.append(argv),
    )

    with pytest.raises(ToolError, match="não permitido"):
        registry.call("open_app", {"name": "notas & del /q C:\\*"})

    assert launched == []


def test_sem_lista_de_apps_nada_abre() -> None:
    launched: list[list[str]] = []
    registry = build_basic_tools(ToolRegistry(), launch=lambda argv: launched.append(argv))

    with pytest.raises(ToolError):
        registry.call("open_app", {"name": "notas"})

    assert launched == []


def test_registro_basico_expoe_as_duas_ferramentas() -> None:
    registry = build_basic_tools(ToolRegistry())

    assert {spec.name for spec in registry.specs()} == {"get_time", "open_app"}
