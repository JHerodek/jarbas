"""Exemplo: relatório semanal de uma pasta, gravado em outra pasta permitida.

Local primeiro: não usa rede nem credencial. O motor lê a pasta de origem com as
ferramentas `list_dir` e `read_file` e grava o relatório com `write_file`, sempre dentro
das pastas permitidas na configuração. A automação nasce sem aprovação, como as demais.
"""

from collections.abc import Sequence
from pathlib import Path

from jarbas.automations.model import AutomationError, EngineStep, Schedule, Step, WeeklySchedule
from jarbas.tools.files import scoped_path
from jarbas.tools.registry import ToolError

NAME = "Relatório semanal"
REPORT_FILE = "relatorio-semanal.md"
# Toda segunda-feira às 8h.
SCHEDULE: Schedule = WeeklySchedule(weekdays=(1,), times=("08:00",))


def build(
    origem: Path, destino: Path, allowed_folders: Sequence[Path]
) -> tuple[str, tuple[Step, ...], Schedule]:
    """Devolve nome, passos e agenda do exemplo. Recusa pastas fora das permitidas."""
    roots = tuple(folder.resolve() for folder in allowed_folders)
    try:
        origem_ok = scoped_path(str(origem), roots)
        destino_ok = scoped_path(str(destino), roots)
    except ToolError as exc:
        raise AutomationError(str(exc)) from exc

    prompt = (
        f"Leia a pasta {origem_ok} com list_dir e read_file. Escreva um relatório semanal curto, "
        "em Markdown, com o total de itens e o que mudou desde a semana passada. "
        f"Grave com write_file em {destino_ok / REPORT_FILE}. "
        "Responda em uma frase dizendo onde gravou."
    )
    return NAME, (EngineStep(prompt),), SCHEDULE
