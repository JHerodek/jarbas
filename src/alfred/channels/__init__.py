"""Canais de mensagem do Alfred (WhatsApp via Baileys)."""

from alfred.channels.whatsapp import (
    AVISO_BANIMENTO,
    CanalWhatsApp,
    EnvioBloqueadoError,
    estado_do_pareamento,
    qr_para_svg_data_url,
)

__all__ = [
    "AVISO_BANIMENTO",
    "CanalWhatsApp",
    "EnvioBloqueadoError",
    "estado_do_pareamento",
    "qr_para_svg_data_url",
]
