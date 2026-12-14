"""Conectores de dados do Alfred (somente leitura)."""

from alfred.connectors.outlook_web import (
    EmailCompleto,
    OutlookWebConnector,
    PastaOutlook,
    ResumoEmail,
    url_do_outlook,
)

__all__ = [
    "EmailCompleto",
    "OutlookWebConnector",
    "PastaOutlook",
    "ResumoEmail",
    "url_do_outlook",
]
