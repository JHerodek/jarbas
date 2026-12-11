"""Liga todas as ferramentas de controle do PC (F8) ao registro único.

Só roda quando `desktop_control_enabled` está ligado na configuração (padrão desligado). Sem a
configuração, nenhuma ferramenta da F8 é registrada. Os três motores recebem as mesmas
ferramentas, porque vêm do mesmo registro.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from jarbas.tools.browser import build_browser_tools
from jarbas.tools.desktop_open import build_desktop_open_tools
from jarbas.tools.input import InputControl, build_input_tools
from jarbas.tools.office_online import build_office_online_tools
from jarbas.tools.outlook import Win32OutlookBackend, build_outlook_tools
from jarbas.tools.registry import ToolRegistry
from jarbas.tools.summaries import MarkStore, SummaryRound, build_summary_tools
from jarbas.tools.teams import build_teams_tools
from jarbas.tools.whatsapp import build_whatsapp_tools
from jarbas.tools.windows_ui import PywinautoBackend, build_windows_ui_tools

Clock = Callable[[], datetime]


@dataclass
class DesktopTools:
    """Peças que o app precisa depois de registrar: o controle da parada e a rodada de resumo."""

    control: InputControl
    rounds: SummaryRound


def build_desktop_tools(
    registry: ToolRegistry,
    folders: Sequence[Path],
    site_aliases: Mapping[str, str],
    *,
    marks: MarkStore,
    clock: Clock,
    engine_name: Callable[[], str],
) -> DesktopTools:
    """Registra as ferramentas da F8 com backends reais (só funcionam no Windows)."""
    build_desktop_open_tools(registry, folders)
    build_browser_tools(registry, site_aliases)
    control = build_input_tools(registry)

    ui = PywinautoBackend()
    outlook = Win32OutlookBackend()
    build_windows_ui_tools(registry, ui)
    build_office_online_tools(registry, control, ui)
    build_outlook_tools(registry, folders, backend=outlook)
    build_teams_tools(registry, ui, control)
    build_whatsapp_tools(registry, ui, control)
    rounds = build_summary_tools(
        registry,
        outlook=outlook,
        ui=ui,
        control=control,
        rounds=SummaryRound(marks=marks, clock=clock),
        engine=engine_name,
    )
    return DesktopTools(control=control, rounds=rounds)
