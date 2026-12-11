"""F9-T12: busca, edição e terminal PowerShell (spec native-tools, AC001–AC008)."""

import asyncio
import subprocess
from pathlib import Path
from typing import Any

import pytest

from jarbas.tools.dev import (
    MAX_SHELL_OUTPUT_CHARS,
    build_dev_tools,
    clean_env,
    touches_system,
)
from jarbas.tools.registry import VOICE_BLOCKED_MESSAGE, ToolError, ToolRegistry


def _tree(root: Path) -> None:
    (root / "notas").mkdir()
    (root / "notas" / "a.md").write_text("Reunião às 10h\nnada\n", encoding="utf-8")
    (root / "notas" / "b.txt").write_text("outra REUNIÃO\n", encoding="utf-8")
    (root / "bin.dat").write_bytes(b"reuni\x00ao")


class _Runner:
    def __init__(self, code: int = 0, output: str = "ok") -> None:
        self.calls: list[tuple[list[str], Path, dict[str, str], float]] = []
        self.code = code
        self.output = output

    def __call__(
        self, argv: list[str], cwd: Path, env: dict[str, str], timeout: float
    ) -> tuple[int, str]:
        self.calls.append((argv, cwd, env, timeout))
        return self.code, self.output


def _confirm(answer: bool, asked: list[str]) -> Any:
    async def confirm(name: str, args: dict[str, Any]) -> bool:
        asked.append(name)
        return answer

    return confirm


def _shell(tmp_path: Path, runner: Any, **kwargs: Any) -> ToolRegistry:
    return build_dev_tools(
        ToolRegistry(),
        [tmp_path],
        shell_enabled=True,
        shell_timeout=5,
        runner=runner,
        powershell=lambda: "powershell.exe",
        **kwargs,
    )


def test_find_files_devolve_caminhos_relativos(tmp_path: Path) -> None:
    _tree(tmp_path)
    registry = build_dev_tools(ToolRegistry(), [tmp_path])
    assert registry.call("find_files", {"pattern": "**/*.md"}) == ["notas/a.md"]


def test_find_files_recusa_fora_das_pastas(tmp_path: Path) -> None:
    registry = build_dev_tools(ToolRegistry(), [tmp_path])
    with pytest.raises(ToolError):
        registry.call("find_files", {"pattern": "*", "path": str(tmp_path.parent)})
    with pytest.raises(ToolError):
        registry.call("find_files", {"pattern": "../*"})


def test_search_text_ignora_caixa_e_binarios(tmp_path: Path) -> None:
    _tree(tmp_path)
    registry = build_dev_tools(ToolRegistry(), [tmp_path])
    result = registry.call("search_text", {"query": "reunião"})
    assert "notas/a.md:1: Reunião às 10h" in result
    assert "notas/b.txt:1: outra REUNIÃO" in result
    assert "bin.dat" not in result
    assert registry.call("search_text", {"query": "inexistente"}) == "Nada encontrado."


def test_search_text_com_regex(tmp_path: Path) -> None:
    _tree(tmp_path)
    registry = build_dev_tools(ToolRegistry(), [tmp_path])
    result = registry.call("search_text", {"query": r"\d+h", "regex": True})
    assert result == "notas/a.md:1: Reunião às 10h"
    with pytest.raises(ToolError):
        registry.call("search_text", {"query": "(", "regex": True})


def test_edit_file_pede_confirmacao_e_troca_uma_vez(tmp_path: Path) -> None:
    _tree(tmp_path)
    registry = build_dev_tools(ToolRegistry(), [tmp_path])
    asked: list[str] = []
    registry.set_confirmation(_confirm(True, asked), 5)
    args = {"path": "notas/a.md", "old_text": "10h", "new_text": "11h"}
    asyncio.run(registry.acall("edit_file", args))
    assert asked == ["edit_file"]
    text = (tmp_path / "notas" / "a.md").read_text(encoding="utf-8")
    assert text.startswith("Reunião às 11h")


def test_edit_file_cancelado_nao_altera(tmp_path: Path) -> None:
    _tree(tmp_path)
    registry = build_dev_tools(ToolRegistry(), [tmp_path])
    registry.set_confirmation(_confirm(False, []), 5)
    args = {"path": "notas/a.md", "old_text": "10h", "new_text": "11h"}
    with pytest.raises(ToolError):
        asyncio.run(registry.acall("edit_file", args))
    assert "10h" in (tmp_path / "notas" / "a.md").read_text(encoding="utf-8")


def test_edit_file_recusa_trecho_ausente_ou_repetido(tmp_path: Path) -> None:
    (tmp_path / "x.txt").write_text("aa aa", encoding="utf-8")
    registry = build_dev_tools(ToolRegistry(), [tmp_path])
    asked: list[str] = []
    registry.set_confirmation(_confirm(True, asked), 5)
    with pytest.raises(ToolError, match="2 vezes"):
        asyncio.run(
            registry.acall("edit_file", {"path": "x.txt", "old_text": "aa", "new_text": "b"})
        )
    with pytest.raises(ToolError, match="não encontrado"):
        asyncio.run(
            registry.acall("edit_file", {"path": "x.txt", "old_text": "zz", "new_text": "b"})
        )
    assert (tmp_path / "x.txt").read_text(encoding="utf-8") == "aa aa"


def test_terminal_nao_existe_sem_shell_enabled(tmp_path: Path) -> None:
    names = {spec.name for spec in build_dev_tools(ToolRegistry(), [tmp_path]).specs()}
    assert names == {"find_files", "search_text", "edit_file"}


def test_terminal_roda_com_confirmacao_na_pasta_e_sem_segredos(tmp_path: Path) -> None:
    runner = _Runner(output="saída")
    env = {"PATH": "x", "GEMINI_API_KEY": "s", "MY_TOKEN": "s", "Anthropic_X": "s"}
    registry = _shell(tmp_path, runner, environ=env)
    asked: list[str] = []
    registry.set_confirmation(_confirm(True, asked), 5)
    result = asyncio.run(registry.acall("run_powershell", {"command": "Get-ChildItem"}))
    assert result == "código 0\nsaída"
    assert asked == ["run_powershell"]
    argv, cwd, passed_env, timeout = runner.calls[0]
    assert argv[:4] == ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command"]
    assert argv[4].endswith("Get-ChildItem")
    assert cwd == tmp_path.resolve()
    assert passed_env == {"PATH": "x"}
    assert timeout == 5


def test_terminal_cancelado_nao_roda(tmp_path: Path) -> None:
    runner = _Runner()
    registry = _shell(tmp_path, runner)
    registry.set_confirmation(_confirm(False, []), 5)
    with pytest.raises(ToolError):
        asyncio.run(registry.acall("run_powershell", {"command": "dir"}))
    assert runner.calls == []


@pytest.mark.parametrize(
    "command",
    [
        "Get-ItemProperty HKLM:\\Software",
        "reg add HKCU\\x",
        "schtasks /create /tn x",
        "Remove-Item C:\\Windows\\Temp\\x",
        "dir 'C:\\Program Files'",
        "bcdedit /set",
        "Format-Volume -DriveLetter D",
    ],
)
def test_terminal_recusa_comandos_de_sistema_antes_de_perguntar(
    tmp_path: Path, command: str
) -> None:
    runner = _Runner()
    registry = _shell(tmp_path, runner)
    asked: list[str] = []
    registry.set_confirmation(_confirm(True, asked), 5)
    assert touches_system(command)
    with pytest.raises(ToolError, match="sistema do Windows"):
        asyncio.run(registry.acall("run_powershell", {"command": command}))
    assert asked == []
    assert runner.calls == []


def test_comando_comum_nao_e_de_sistema() -> None:
    assert not touches_system("Get-ChildItem -Recurse *.md | Measure-Object")
    assert not touches_system("git status")


def test_terminal_bloqueado_durante_pedido_de_voz(tmp_path: Path) -> None:
    runner = _Runner()
    registry = _shell(tmp_path, runner)
    asked: list[str] = []
    registry.set_confirmation(_confirm(True, asked), 5)
    registry.set_voice_check(lambda: True)
    with pytest.raises(ToolError) as error:
        asyncio.run(registry.acall("run_powershell", {"command": "dir"}))
    assert str(error.value) == VOICE_BLOCKED_MESSAGE
    assert asked == []
    assert runner.calls == []
    # As outras ferramentas continuam valendo por voz.
    assert registry.call("find_files", {"pattern": "*"}) == []


def test_terminal_corta_saida_longa(tmp_path: Path) -> None:
    runner = _Runner(output="x" * (MAX_SHELL_OUTPUT_CHARS + 50))
    registry = _shell(tmp_path, runner)
    registry.set_confirmation(_confirm(True, []), 5)
    result = asyncio.run(registry.acall("run_powershell", {"command": "dir"}))
    assert result.endswith("saída cortada")


def test_terminal_trata_tempo_limite(tmp_path: Path) -> None:
    def slow(argv: list[str], cwd: Path, env: dict[str, str], timeout: float) -> tuple[int, str]:
        raise subprocess.TimeoutExpired(argv, timeout)

    registry = _shell(tmp_path, slow)
    registry.set_confirmation(_confirm(True, []), 5)
    with pytest.raises(ToolError, match="tempo limite"):
        asyncio.run(registry.acall("run_powershell", {"command": "dir"}))


def test_terminal_sem_pasta_ou_sem_powershell_recusa(tmp_path: Path) -> None:
    registry = build_dev_tools(
        ToolRegistry(), [], shell_enabled=True, runner=_Runner(), powershell=lambda: "p"
    )
    registry.set_confirmation(_confirm(True, []), 5)
    with pytest.raises(ToolError, match="pasta"):
        asyncio.run(registry.acall("run_powershell", {"command": "dir"}))
    registry = build_dev_tools(
        ToolRegistry(), [tmp_path], shell_enabled=True, runner=_Runner(), powershell=lambda: None
    )
    registry.set_confirmation(_confirm(True, []), 5)
    with pytest.raises(ToolError, match="PowerShell"):
        asyncio.run(registry.acall("run_powershell", {"command": "dir"}))


def test_clean_env_remove_segredos() -> None:
    assert clean_env({"PATH": "1", "GITHUB_TOKEN": "2", "db_password": "3"}) == {"PATH": "1"}
