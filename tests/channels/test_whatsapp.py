"""Canal WhatsApp com um bridge falso (protocolo JSON-line simulado). Nenhum Node, nenhuma conta."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

import pytest
from openjarvis.channels._stubs import ChannelStatus

from alfred.channels import (
    AVISO_BANIMENTO,
    CanalWhatsApp,
    EnvioBloqueadoError,
    estado_do_pareamento,
    qr_para_svg_data_url,
)


def _canal(tmp_path: Path) -> CanalWhatsApp:
    return CanalWhatsApp(tmp_path / "whatsapp-auth")


def test_sem_canal_o_estado_e_desligado() -> None:
    estado = estado_do_pareamento(None)
    assert estado["estado"] == "desligado"
    assert estado["qr"] is None
    assert estado["aviso"] == AVISO_BANIMENTO


def test_sem_qr_recebido_o_estado_e_desconectado(tmp_path: Path) -> None:
    assert estado_do_pareamento(_canal(tmp_path))["estado"] == "desconectado"


def test_qr_do_bridge_vira_imagem_svg_para_a_interface(tmp_path: Path) -> None:
    canal = _canal(tmp_path)
    canal._handle_bridge_event({"type": "qr", "data": "2@QR-EXEMPLO,ABC"})

    estado = estado_do_pareamento(canal)

    assert estado["estado"] == "aguardando_qr"
    assert estado["qr"].startswith("data:image/svg+xml;base64,")
    svg = base64.b64decode(estado["qr"].split(",", 1)[1]).decode("utf-8")
    assert "<svg" in svg


def test_status_conectado_esconde_o_qr(tmp_path: Path) -> None:
    canal = _canal(tmp_path)
    canal._handle_bridge_event({"type": "qr", "data": "2@QR"})
    canal._handle_bridge_event({"type": "status", "status": "connected"})

    estado = estado_do_pareamento(canal)

    assert estado["estado"] == "conectado"
    assert estado["qr"] is None


def test_qr_svg_nao_contem_html_executavel() -> None:
    url = qr_para_svg_data_url("<script>alert(1)</script>")
    assert url.startswith("data:image/svg+xml;base64,")
    assert "<script" not in base64.b64decode(url.split(",", 1)[1]).decode("utf-8")


def test_mensagem_recebida_chega_ao_handler(tmp_path: Path) -> None:
    canal = _canal(tmp_path)
    recebidas: list[Any] = []
    canal.on_message(recebidas.append)

    canal._handle_bridge_event(
        {
            "type": "message",
            "sender": "5511999990000",
            "text": "Oi, tudo bem?",
            "message_id": "MSG1",
            "jid": "5511999990000@s.whatsapp.net",
        }
    )

    assert len(recebidas) == 1
    assert recebidas[0].content == "Oi, tudo bem?"
    assert recebidas[0].message_id == "MSG1"


def test_send_direto_e_bloqueado_e_nada_e_escrito(tmp_path: Path) -> None:
    canal = _canal(tmp_path)
    escritos: list[dict[str, Any]] = []
    canal._write_command = escritos.append  # type: ignore[method-assign]
    canal._process = object()  # type: ignore[assignment]
    canal._status = ChannelStatus.CONNECTED

    with pytest.raises(EnvioBloqueadoError, match="confirmação"):
        canal.send("5511999990000@s.whatsapp.net", "Oi")

    assert escritos == []


def test_envio_confirmado_escreve_no_bridge(tmp_path: Path) -> None:
    canal = _canal(tmp_path)
    escritos: list[dict[str, Any]] = []
    canal._write_command = escritos.append  # type: ignore[method-assign]
    canal._process = object()  # type: ignore[assignment]
    canal._status = ChannelStatus.CONNECTED

    assert canal.enviar_confirmado("5511999990000@s.whatsapp.net", "Oi") is True
    assert escritos == [{"type": "send", "jid": "5511999990000@s.whatsapp.net", "text": "Oi"}]


def test_envio_confirmado_sem_bridge_conectado_nao_envia(tmp_path: Path) -> None:
    canal = _canal(tmp_path)
    escritos: list[dict[str, Any]] = []
    canal._write_command = escritos.append  # type: ignore[method-assign]

    assert canal.enviar_confirmado("5511999990000@s.whatsapp.net", "Oi") is False
    assert escritos == []
