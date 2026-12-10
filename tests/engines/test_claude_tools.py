import asyncio
from collections.abc import AsyncIterator
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from claude_agent_sdk import ClaudeAgentOptions, ResultMessage

import jarbas.engines.claude as claude_module
from jarbas.engines.base import Message
from jarbas.engines.claude import MCP_SERVER_NAME, NATIVE_TOOLS, ClaudeEngine, _sdk_tool
from jarbas.tools.basic import build_basic_tools
from jarbas.tools.files import build_file_tools
from jarbas.tools.registry import ToolRegistry

PERSONA = "Você é um mordomo formal."
REGISTRY_TOOLS = ("get_time", "open_app", "list_dir", "read_file", "write_file")


def _registry(folder: Path) -> ToolRegistry:
    registry = build_basic_tools(
        ToolRegistry(),
        now=lambda: datetime(2026, 12, 10, 9, 30),
        apps={"notas": "C:/Apps/notas.exe"},
        launch=lambda argv: None,
    )
    return build_file_tools(registry, [folder])


def _capture_options(monkeypatch: pytest.MonkeyPatch, engine: ClaudeEngine) -> ClaudeAgentOptions:
    """Roda uma resposta com `query` simulado e devolve as opções que o motor enviou."""
    captured: list[ClaudeAgentOptions] = []

    async def fake_query(
        *, prompt: str, options: ClaudeAgentOptions | None = None
    ) -> AsyncIterator[Any]:
        assert options is not None
        captured.append(options)
        yield ResultMessage(
            subtype="success",
            duration_ms=1,
            duration_api_ms=1,
            is_error=False,
            num_turns=1,
            session_id="sessao-teste",
            result=None,
        )

    monkeypatch.setattr(claude_module, "query", fake_query)

    async def run() -> None:
        async for _ in engine.reply([Message("user", "oi")], []):
            pass

    asyncio.run(run())
    return captured[0]


def test_servidor_mcp_do_jarbas_e_enviado_ao_sdk(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    options = _capture_options(
        monkeypatch, ClaudeEngine(system_prompt=PERSONA, registry=_registry(tmp_path))
    )

    server = options.mcp_servers[MCP_SERVER_NAME]
    assert server["type"] == "sdk"
    assert server["name"] == MCP_SERVER_NAME


def test_ferramentas_permitidas_sao_as_do_registro_mais_as_nativas(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    options = _capture_options(
        monkeypatch, ClaudeEngine(system_prompt=PERSONA, registry=_registry(tmp_path))
    )

    expected_mcp = {f"mcp__{MCP_SERVER_NAME}__{name}" for name in REGISTRY_TOOLS}
    # Pré-aprovadas: só o registro. As nativas passam por can_use_tool (ver test_permissoes).
    assert set(options.allowed_tools) == expected_mcp
    assert options.tools == list(NATIVE_TOOLS)


def test_sem_registro_nao_ha_servidor_mcp(monkeypatch: pytest.MonkeyPatch) -> None:
    options = _capture_options(monkeypatch, ClaudeEngine(system_prompt=PERSONA))

    assert options.mcp_servers == {}
    assert options.allowed_tools == []


def test_handler_executa_a_ferramenta_e_devolve_texto(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    (tmp_path / "nota.txt").write_text("olá", encoding="utf-8")
    spec = next(s for s in registry.specs() if s.name == "read_file")

    result = asyncio.run(_sdk_tool(registry, spec).handler({"path": "nota.txt"}))

    assert result == {"content": [{"type": "text", "text": "olá"}]}


def test_handler_devolve_erro_quando_o_registro_recusa(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    spec = next(s for s in registry.specs() if s.name == "read_file")

    result = asyncio.run(_sdk_tool(registry, spec).handler({"path": "../fora.txt"}))

    assert result["is_error"] is True
    assert "fora das pastas permitidas" in result["content"][0]["text"]


def test_open_app_fora_da_lista_e_recusado_pelo_handler(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    spec = next(s for s in registry.specs() if s.name == "open_app")

    result = asyncio.run(_sdk_tool(registry, spec).handler({"name": "cmd"}))

    assert result["is_error"] is True
