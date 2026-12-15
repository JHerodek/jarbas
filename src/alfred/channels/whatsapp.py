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
import json
import logging
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import qrcode
from openjarvis.channels._stubs import ChannelStatus
from openjarvis.channels.whatsapp_baileys import WhatsAppBaileysChannel
from qrcode.image.svg import SvgPathImage

from alfred.segredos import ocultar_segredos

_log = logging.getLogger(__name__)

AVISO_BANIMENTO = (
    "O WhatsApp não aprova este tipo de conexão: sua conta pode ser banida. "
    "Use por sua conta e risco."
)
MENSAGEM_ENVIO_BLOQUEADO = (
    "Envio de WhatsApp só acontece depois da sua confirmação na tela. Nada foi enviado."
)
# Sem QR depois disso, a tela deixa de mostrar "conectando" e mostra o que conferir.
SEGUNDOS_ATE_AVISAR_SEM_QR = 45.0
# O Baileys escreve muito e, sem internet, repete a mesma linha; o log guarda só o começo.
MAX_LINHAS_DA_PONTE_NO_LOG = 120
TAMANHO_MAXIMO_DA_LINHA = 300
# A bridge desenha o QR no stderr com estes blocos: é credencial e nunca vai para o log.
_BLOCOS_DE_QR = frozenset("█▀▄")
_TIPOS_CONHECIDOS = frozenset({"status", "qr", "message", "error"})


class EnvioBloqueadoError(Exception):
    """Tentativa de enviar sem passar pelo portão de confirmação."""

    def __init__(self) -> None:
        super().__init__(MENSAGEM_ENVIO_BLOQUEADO)


# OpenJarvis não tem tipos para o pacote: a herança de Any é esperada (ver rules/code-style.md).
class CanalWhatsApp(WhatsAppBaileysChannel):  # type: ignore[misc]
    """Canal Baileys do Alfred, com a autenticação na pasta de dados do usuário."""

    def __init__(self, pasta_auth: Path, *, relogio: Callable[[], float] = time.monotonic) -> None:
        super().__init__(auth_dir=str(pasta_auth), assistant_name="Alfred")
        self._relogio = relogio
        self._iniciado_em: float | None = None
        self._codigo_de_saida: int | None = None
        self._linhas_no_log = 0

    def qr_atual(self) -> str:
        """Texto do QR de pareamento mais recente; vazio se ainda não chegou."""
        return str(self._last_qr or "")

    # Visibilidade da ponte ---------------------------------------------------------------
    # O OpenJarvis guarda stderr num cano que ninguém lê e joga fora tudo o que a bridge escreve
    # fora do protocolo. Sem isto, uma bridge que não consegue conectar não deixa nenhum rastro.

    def connect(self) -> None:
        """Sobe a bridge e passa a gravar no log o que ela escreve e como ela termina."""
        super().connect()
        processo = self._process
        if processo is None:
            return
        self._iniciado_em = self._relogio()
        self._codigo_de_saida = None
        self._linhas_no_log = 0
        threading.Thread(
            target=self._ler_stderr, args=(processo,), daemon=True, name="whatsapp-stderr"
        ).start()
        threading.Thread(
            target=self._vigiar, args=(processo,), daemon=True, name="whatsapp-vigia"
        ).start()

    def _registrar_linha(self, origem: str, texto: str) -> None:
        linha = texto.strip()
        if not linha or any(c in _BLOCOS_DE_QR for c in linha):
            return
        if self._linhas_no_log >= MAX_LINHAS_DA_PONTE_NO_LOG:
            if self._linhas_no_log == MAX_LINHAS_DA_PONTE_NO_LOG:
                _log.info("Ponte do WhatsApp: mais mensagens omitidas.")
                self._linhas_no_log += 1
            return
        self._linhas_no_log += 1
        _log.info(
            "Ponte do WhatsApp (%s): %s", origem, ocultar_segredos(linha)[:TAMANHO_MAXIMO_DA_LINHA]
        )

    def _ler_stderr(self, processo: subprocess.Popen[str]) -> None:
        if processo.stderr is None:
            return
        try:
            for linha in processo.stderr:
                self._registrar_linha("stderr", linha)
        except (OSError, ValueError):  # o cano fecha quando o processo termina
            return

    def _vigiar(self, processo: subprocess.Popen[str]) -> None:
        codigo = processo.wait()
        if self._stop_event.is_set() or processo is not self._process:
            return
        self._codigo_de_saida = codigo
        self._status = ChannelStatus.ERROR
        _log.warning("A ponte do WhatsApp terminou sozinha (código %s).", codigo)

    def _reader_loop(self) -> None:
        """Lê o stdout da bridge: eventos do protocolo seguem para o canal; o resto vai ao log."""
        processo = self._process
        if processo is None or processo.stdout is None:
            return
        try:
            for bruta in processo.stdout:
                if self._stop_event.is_set():
                    break
                linha = bruta.strip()
                if not linha:
                    continue
                try:
                    evento = json.loads(linha)
                except json.JSONDecodeError:
                    self._registrar_linha("saida", linha)
                    continue
                if not isinstance(evento, dict):
                    continue
                tipo = evento.get("type")
                if tipo == "status":
                    self._registrar_linha("estado", str(evento.get("status", "")))
                elif tipo not in _TIPOS_CONHECIDOS:
                    # Linhas de log do próprio Baileys (JSON sem "type").
                    self._registrar_linha("baileys", linha)
                self._handle_bridge_event(evento)
        except Exception:
            if not self._stop_event.is_set():
                _log.exception("Erro ao ler a saída da ponte do WhatsApp.")
                self._status = ChannelStatus.ERROR

    def motivo_sem_qr(self) -> str | None:
        """Por que a tela segue sem QR, quando já dá para dizer; None enquanto ainda é cedo."""
        if self._codigo_de_saida is not None:
            return (
                f"A ponte do WhatsApp parou sozinha (código {self._codigo_de_saida}). "
                "Baixe o log em Configurações para ver o motivo."
            )
        if self._iniciado_em is None:
            return None
        espera = self._relogio() - self._iniciado_em
        if espera >= SEGUNDOS_ATE_AVISAR_SEM_QR:
            return (
                f"A ponte está rodando há {int(espera)} s, mas o WhatsApp não devolveu o QR. "
                "Confira a internet, a VPN e o proxy; o log em Configurações mostra o que a "
                "ponte recebeu."
            )
        return None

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
    """QR como `data:image/svg+xml;base64,...`, pronto para `<img src>` (sem HTML executável).

    Com fundo branco e margem de 4 módulos: o `SvgPathImage` não desenha fundo, e o QR (preto) some
    na tela escura. Um só caminho evita as frestas entre módulos que o `SvgFillImage` deixa.
    """
    imagem = qrcode.make(texto, image_factory=SvgPathImage, box_size=8, border=4)
    buffer = io.BytesIO()
    imagem.save(buffer)
    svg = (
        buffer.getvalue()
        .decode("utf-8")
        .replace("<path ", '<rect width="100%" height="100%" fill="#ffffff"/><path ', 1)
    )
    codificado = base64.b64encode(svg.encode("utf-8")).decode("ascii")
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
    resposta: dict[str, Any] = {"estado": "desconectado", "qr": None, "aviso": AVISO_BANIMENTO}
    motivo = canal.motivo_sem_qr()
    if motivo is not None:
        resposta["erro"] = motivo
    return resposta
