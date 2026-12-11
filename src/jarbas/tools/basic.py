"""Ferramentas básicas do registro: hora e abrir app.

`open_app` só abre apps listados no mapa informado (nome → caminho do executável).
O executável é iniciado sem shell, com a lista de argumentos. Sem mapa, nada abre.
"""

import subprocess
from collections.abc import Callable, Mapping
from datetime import datetime

from jarbas.tools.registry import ToolError, ToolRegistry

Launcher = Callable[[list[str]], None]


def _default_launch(argv: list[str]) -> None:
    subprocess.Popen(argv, close_fds=True)  # noqa: S603 - argv fixo, sem shell


def build_basic_tools(
    registry: ToolRegistry,
    *,
    now: Callable[[], datetime] = datetime.now,
    apps: Mapping[str, str] | None = None,
    launch: Launcher = _default_launch,
) -> ToolRegistry:
    """Registra `get_time` e `open_app` no registro informado e devolve o próprio registro."""
    allowed_apps: dict[str, str] = dict(apps or {})

    def get_time() -> str:
        """Hora atual no formato HH:MM."""
        return now().strftime("%H:%M")

    def open_app(name: str) -> str:
        """Abre um app da lista permitida pelo nome."""
        executable = allowed_apps.get(name)
        if executable is None:
            raise ToolError(f"app não permitido: {name}")
        launch([executable])
        return f"{name} aberto."

    registry.add(get_time, "Diz a hora atual do computador.")
    registry.add(
        open_app,
        "Abre um app da lista permitida pelo nome.",
        params={"name": "Nome do app, ex.: calculadora, bloco de notas, powershell"},
    )
    return registry
