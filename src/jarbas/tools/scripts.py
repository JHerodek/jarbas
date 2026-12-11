"""Ferramenta `run_script`: executa só scripts cadastrados, sem shell.

O comando de cada script é fixo e vem da configuração. Os argumentos recebidos do motor
ou da voz são separados por espaço e entram na lista de argumentos como texto puro:
metacaracteres de shell (`&`, `|`, `;`, `>`) não têm efeito, porque nunca há shell.
"""

import subprocess
from collections.abc import Mapping, Sequence

from jarbas.tools.registry import ToolError, ToolRegistry

DEFAULT_TIMEOUT_SECONDS = 30.0
MAX_OUTPUT_CHARS = 4000


def build_script_tools(
    registry: ToolRegistry,
    scripts: Mapping[str, Sequence[str]],
    *,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> ToolRegistry:
    """Registra `run_script` com os scripts cadastrados (nome → comando e argumentos fixos)."""
    commands = {name: list(command) for name, command in scripts.items()}

    def run_script(name: str, args: str = "") -> str:
        """Executa um script cadastrado pelo nome, com argumentos separados por espaço."""
        command = commands.get(name)
        if command is None:
            raise ToolError(f"script não cadastrado: {name}")
        argv = [*command, *args.split()]
        try:
            completed = subprocess.run(
                argv,
                capture_output=True,
                text=True,
                timeout=timeout,
                shell=False,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise ToolError(f"tempo limite excedido: {name}") from exc
        output = (completed.stdout + completed.stderr)[:MAX_OUTPUT_CHARS]
        return f"código {completed.returncode}\n{output}"

    registry.add(
        run_script,
        "Executa um script cadastrado pelo nome, com argumentos opcionais.",
        params={
            "name": "Nome do script cadastrado",
            "args": "Argumentos separados por espaço. Opcional.",
        },
    )
    return registry
