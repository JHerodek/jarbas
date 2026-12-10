import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.scripts import build_script_tools

ECHO_ARGS = [sys.executable, "-c", "import sys; print(sys.argv[1:])"]


def _registry(timeout: float = 10.0) -> ToolRegistry:
    scripts = {
        "eco": ECHO_ARGS,
        "dorme": [sys.executable, "-c", "import time; time.sleep(5)"],
    }
    return build_script_tools(ToolRegistry(), scripts, timeout=timeout)


def test_script_cadastrado_roda_e_devolve_saida() -> None:
    result = _registry().call("run_script", {"name": "eco", "args": "um dois"})

    assert result.startswith("código 0\n")
    assert "['um', 'dois']" in result


def test_script_sem_argumentos() -> None:
    result = _registry().call("run_script", {"name": "eco"})

    assert "[]" in result


def test_nome_desconhecido_e_rejeitado_sem_executar(monkeypatch: pytest.MonkeyPatch) -> None:
    def proibido(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("não deve executar")

    monkeypatch.setattr(subprocess, "run", proibido)

    with pytest.raises(ToolError, match="não cadastrado"):
        _registry().call("run_script", {"name": "rm", "args": "-rf /"})


def test_metacaracteres_de_shell_viram_texto(tmp_path: Path) -> None:
    arquivo = tmp_path / "nao-deve-existir.txt"
    args = f"a&&b;c|d>{arquivo} `x` $(y)"

    result = _registry().call("run_script", {"name": "eco", "args": args})

    assert "'a&&b;c|d>" in result
    assert "'`x`'" in result
    assert not arquivo.exists()


def test_shell_nunca_e_usado(monkeypatch: pytest.MonkeyPatch) -> None:
    chamadas: list[dict[str, Any]] = []
    real_run = subprocess.run

    def espiao(argv: list[str], **kwargs: Any) -> Any:
        chamadas.append({"argv": argv, **kwargs})
        return real_run(argv, **kwargs)

    monkeypatch.setattr(subprocess, "run", espiao)

    _registry().call("run_script", {"name": "eco", "args": "x"})

    assert chamadas[0]["shell"] is False
    assert chamadas[0]["argv"] == [*ECHO_ARGS, "x"]


def test_tempo_limite_excedido_e_recusado() -> None:
    with pytest.raises(ToolError, match="tempo limite"):
        _registry(timeout=0.5).call("run_script", {"name": "dorme"})
