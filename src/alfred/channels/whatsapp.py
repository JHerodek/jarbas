"""Canal WhatsApp do Alfred, sobre o `WhatsAppBaileysChannel` do OpenJarvis.

Não se edita o OpenJarvis: a classe é estendida por herança. Regras aplicadas aqui:
- A autenticação fica em `whatsapp-auth/` da pasta de dados (nunca no repositório).
- O QR de pareamento é mostrado na interface, em pt-BR, com aviso de risco de banimento.
- Nenhum envio sai sem confirmação: `send` é bloqueado, e só `enviar_confirmado` envia,
  para ser chamado pelo portão de confirmação (F2-T06).
"""

from __future__ import annotations

import base64
import io
from pathlib import Path
from typing import Any

import qrcode
from openjarvis.channels.whatsapp_baileys import WhatsAppBaileysChannel
from qrcode.image.svg import SvgPathImage

AVISO_BANIMENTO = (
    "O WhatsApp não aprova este tipo de conexão: sua conta pode ser banida. "
    "Use por sua conta e risco."
)
MENSAGEM_ENVIO_BLOQUEADO = (
    "Envio de WhatsApp só acontece depois da sua confirmação na tela. Nada foi enviado."
)


class EnvioBloqueadoError(Exception):
    """Tentativa de enviar sem passar pelo portão de confirmação."""

    def __init__(self) -> None:
        super().__init__(MENSAGEM_ENVIO_BLOQUEADO)


# OpenJarvis não tem tipos para o pacote: a herança de Any é esperada (ver rules/code-style.md).
class CanalWhatsApp(WhatsAppBaileysChannel):  # type: ignore[misc]
    """Canal Baileys do Alfred, com a autenticação na pasta de dados do usuário."""

    def __init__(self, pasta_auth: Path) -> None:
        super().__init__(auth_dir=str(pasta_auth), assistant_name="Alfred")

    def qr_atual(self) -> str:
        """Texto do QR de pareamento mais recente; vazio se ainda não chegou."""
        return str(self._last_qr or "")

    def send(
        self,
        channel: str,
        content: str,
        *,
        conversation_id: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> bool:
        """Bloqueado: o envio só acontece por `enviar_confirmado`."""
        raise EnvioBloqueadoError()

    def enviar_confirmado(self, jid: str, texto: str) -> bool:
        """Envia uma mensagem. Só deve ser chamado depois da confirmação do usuário."""
        return bool(super().send(jid, texto))


def qr_para_svg_data_url(texto: str) -> str:
    """QR como `data:image/svg+xml;base64,...`, pronto para `<img src>` (sem HTML executável)."""
    imagem = qrcode.make(texto, image_factory=SvgPathImage, box_size=8, border=2)
    buffer = io.BytesIO()
    imagem.save(buffer)
    codificado = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/svg+xml;base64,{codificado}"


def estado_do_pareamento(canal: CanalWhatsApp | None) -> dict[str, Any]:
    """Estado para a tela: `desligado`, `aguardando_qr`, `conectado` ou `desconectado`."""
    if canal is None:
        return {"estado": "desligado", "qr": None, "aviso": AVISO_BANIMENTO}
    status = canal.status().value
    if status == "connected":
        return {"estado": "conectado", "qr": None, "aviso": AVISO_BANIMENTO}
    texto = canal.qr_atual()
    if texto:
        return {
            "estado": "aguardando_qr",
            "qr": qr_para_svg_data_url(texto),
            "aviso": AVISO_BANIMENTO,
        }
    return {"estado": "desconectado", "qr": None, "aviso": AVISO_BANIMENTO}
