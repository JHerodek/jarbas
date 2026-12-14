"""Conectores de dados do Alfred (somente leitura)."""

from alfred.connectors.outlook_calendar_web import EventoAgenda, OutlookCalendarWebConnector
from alfred.connectors.outlook_web import (
    EmailCompleto,
    OutlookWebConnector,
    PastaOutlook,
    ResumoEmail,
    url_do_outlook,
)

__all__ = [
    "EventoAgenda",
    "OutlookCalendarWebConnector",
    "EmailCompleto",
    "OutlookWebConnector",
    "PastaOutlook",
    "ResumoEmail",
    "url_do_outlook",
]
