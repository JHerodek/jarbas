import asyncio
from pathlib import Path
from typing import Any

from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny, ToolPermissionContext

from jarbas.engines.claude import ClaudeEngine

PERSONA = "Você é um mordomo formal."


def _ask(
    engine: ClaudeEngine, tool: str, args: dict[str, Any]
) -> PermissionResultAllow | PermissionResultDeny:
    context = ToolPermissionContext(signal=None, suggestions=[])
    return asyncio.run(engine._can_use_tool(tool, args, context))


def _engine(folder: Path, answer: bool | None = None) -> tuple[ClaudeEngine, list[str]]:
    """Motor com uma pasta permitida; `answer` simula a resposta do usuário na tela."""
    asked: list[str] = []

    async def confirm(tool: str, args: dict[str, Any]) -> bool:
        asked.append(tool)
        return bool(answer)

    engine = ClaudeEngine(
        system_prompt=PERSONA,
        folders=[folder],
        confirm=confirm if answer is not None else None,
    )
    return engine, asked


def test_mcp_do_registro_passa_direto(tmp_path: Path) -> None:
    engine, _ = _engine(tmp_path)

    result = _ask(engine, "mcp__jarbas__get_time", {})

    assert isinstance(result, PermissionResultAllow)


def test_leitura_dentro_da_pasta_e_permitida(tmp_path: Path) -> None:
    engine, asked = _engine(tmp_path)

    assert isinstance(_ask(engine, "Read", {"file_path": "nota.txt"}), PermissionResultAllow)
    assert isinstance(_ask(engine, "Glob", {"pattern": "*.txt"}), PermissionResultAllow)
    assert isinstance(_ask(engine, "Grep", {"pattern": "x", "path": "."}), PermissionResultAllow)
    assert asked == []  # leitura não pede confirmação


def test_leitura_fora_da_pasta_e_recusada(tmp_path: Path) -> None:
    pasta = tmp_path / "permitida"
    pasta.mkdir()
    engine, _ = _engine(pasta)

    for tool, args in [
        ("Read", {"file_path": str(tmp_path / "segredo.txt")}),
        ("Read", {"file_path": "../segredo.txt"}),
        ("Glob", {"pattern": "*", "path": str(tmp_path)}),
        ("Grep", {"pattern": "x", "path": "../"}),
    ]:
        result = _ask(engine, tool, args)
        assert isinstance(result, PermissionResultDeny), (tool, args)
        assert "fora das pastas permitidas" in result.message


def test_escrita_sem_confirmacao_do_usuario_e_recusada(tmp_path: Path) -> None:
    engine, asked = _engine(tmp_path, answer=False)

    result = _ask(engine, "Write", {"file_path": "nova.txt", "content": "x"})

    assert isinstance(result, PermissionResultDeny)
    assert result.message == "recusado pelo usuário"
    assert asked == ["Write"]


def test_escrita_com_confirmacao_do_usuario_e_permitida(tmp_path: Path) -> None:
    engine, asked = _engine(tmp_path, answer=True)

    result = _ask(engine, "Edit", {"file_path": "nota.txt"})

    assert isinstance(result, PermissionResultAllow)
    assert asked == ["Edit"]


def test_escrita_fora_da_pasta_nem_pergunta(tmp_path: Path) -> None:
    pasta = tmp_path / "permitida"
    pasta.mkdir()
    engine, asked = _engine(pasta, answer=True)

    result = _ask(engine, "Write", {"file_path": str(tmp_path / "fora.txt"), "content": "x"})

    assert isinstance(result, PermissionResultDeny)
    assert asked == []


def test_bash_exige_confirmacao(tmp_path: Path) -> None:
    recusado, asked_no = _engine(tmp_path, answer=False)
    aceito, asked_yes = _engine(tmp_path, answer=True)

    assert isinstance(_ask(recusado, "Bash", {"command": "dir"}), PermissionResultDeny)
    assert isinstance(_ask(aceito, "Bash", {"command": "dir"}), PermissionResultAllow)
    assert asked_no == ["Bash"] and asked_yes == ["Bash"]


def test_sem_confirmacao_configurada_escrita_e_bash_sao_recusados(tmp_path: Path) -> None:
    engine = ClaudeEngine(system_prompt=PERSONA, folders=[tmp_path])

    assert isinstance(_ask(engine, "Bash", {"command": "dir"}), PermissionResultDeny)
    assert isinstance(_ask(engine, "Write", {"file_path": "a.txt"}), PermissionResultDeny)


def test_sem_pasta_permitida_nenhuma_nativa_roda(tmp_path: Path) -> None:
    engine = ClaudeEngine(system_prompt=PERSONA, confirm=_always_yes)

    for tool in ("Read", "Glob", "Grep", "Write", "Edit", "Bash"):
        assert isinstance(_ask(engine, tool, {}), PermissionResultDeny), tool


def test_ferramenta_desconhecida_e_recusada(tmp_path: Path) -> None:
    engine, _ = _engine(tmp_path, answer=True)

    assert isinstance(_ask(engine, "WebFetch", {"url": "http://x"}), PermissionResultDeny)


def test_cwd_e_a_primeira_pasta_permitida(tmp_path: Path) -> None:
    primeira = tmp_path / "um"
    segunda = tmp_path / "dois"
    primeira.mkdir()
    segunda.mkdir()
    engine = ClaudeEngine(system_prompt=PERSONA, folders=[primeira, segunda])

    assert engine._options().cwd == str(primeira.resolve())


async def _always_yes(tool: str, args: dict[str, Any]) -> bool:
    return True
