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


# --- Visibilidade da ponte: o que ela escreve vai para o log, o QR nunca -----------------------

import logging  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402

BRIDGE_FALSA = r"""
import json, sys, time
print("linha solta fora do protocolo", flush=True)
erro = "Error: WebSocket Error (getaddrinfo ENOTFOUND web.whatsapp.com)"
print(json.dumps({"level": 30, "msg": erro, "jid": "5511999998888@s.whatsapp.net"}), flush=True)
print(json.dumps({"type": "status", "status": "disconnected"}), flush=True)
print(json.dumps({"type": "qr", "data": "SEGREDO-DO-QR-123"}), flush=True)
print("█▀▀▀▀▀█ ▄▄ █▀▀▀▀▀█", file=sys.stderr, flush=True)
print("Conexao fechada (codigo 405) key=AIzaFAKEFAKEFAKE9999", file=sys.stderr, flush=True)
if sys.argv[1] == "morre":
    sys.exit(3)
time.sleep(60)
"""


def _canal_com_bridge_falsa(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, modo: str, relogio: Any = time.monotonic
) -> CanalWhatsApp:
    script = tmp_path / "bridge_falsa.py"
    script.write_text(BRIDGE_FALSA, encoding="utf-8")
    monkeypatch.setattr(CanalWhatsApp, "_ensure_bridge", lambda self: script)
    real = subprocess.Popen

    def popen(_comando: list[str], **kwargs: Any) -> subprocess.Popen[str]:
        return real([sys.executable, str(script), modo], **kwargs)

    monkeypatch.setattr("openjarvis.channels.whatsapp_baileys.subprocess.Popen", popen)
    return CanalWhatsApp(tmp_path / "auth", relogio=relogio)


def _esperar(condicao: Any, segundos: float = 10.0) -> None:
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        if condicao():
            return
        time.sleep(0.05)
    raise AssertionError("a condição não ficou verdadeira a tempo")


def test_ponte_que_para_deixa_rastro_no_log_e_vira_erro(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    canal = _canal_com_bridge_falsa(tmp_path, monkeypatch, "morre")

    canal.connect()
    _esperar(lambda: canal.status() == ChannelStatus.ERROR)
    _esperar(lambda: "terminou sozinha" in caplog.text)
    _esperar(lambda: "codigo 405" in caplog.text)

    assert "linha solta fora do protocolo" in caplog.text
    assert "ENOTFOUND web.whatsapp.com" in caplog.text
    assert "estado): disconnected" in caplog.text
    assert "código 3" in caplog.text
    # Segredos, QR e número de telefone nunca chegam ao log.
    assert "SEGREDO-DO-QR-123" not in caplog.text
    assert "█" not in caplog.text
    assert "AIzaFAKEFAKE" not in caplog.text
    assert "5511999998888" not in caplog.text
    assert "parou sozinha (código 3)" in (canal.motivo_sem_qr() or "")


def test_estado_sem_qr_traz_o_motivo_para_a_tela(tmp_path: Path) -> None:
    canal = _canal(tmp_path)
    assert "erro" not in estado_do_pareamento(canal)

    canal._codigo_de_saida = 3
    estado = estado_do_pareamento(canal)

    assert estado["estado"] == "desconectado"
    assert "código 3" in estado["erro"]


def test_ponte_viva_sem_qr_avisa_depois_de_45_segundos(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    agora = [0.0]
    canal = _canal_com_bridge_falsa(tmp_path, monkeypatch, "fica", relogio=lambda: agora[0])
    canal.connect()
    try:
        assert canal.motivo_sem_qr() is None
        agora[0] = 60.0
        motivo = canal.motivo_sem_qr()
        assert motivo is not None and "não devolveu o QR" in motivo
    finally:
        canal.disconnect()


def test_encerrar_o_canal_nao_conta_como_falha(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    canal = _canal_com_bridge_falsa(tmp_path, monkeypatch, "fica")
    canal.connect()
    canal.disconnect()
    time.sleep(0.3)

    assert "terminou sozinha" not in caplog.text
    assert canal.motivo_sem_qr() is None


def test_log_da_ponte_tem_limite_de_linhas(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    canal = _canal(tmp_path)
    for i in range(500):
        canal._registrar_linha("saida", f"linha {i}")

    assert caplog.text.count("Ponte do WhatsApp (saida)") == 120
    assert "mais mensagens omitidas" in caplog.text


def test_qr_tem_fundo_branco_para_aparecer_na_tela_escura() -> None:
    url = qr_para_svg_data_url("2@QR-EXEMPLO,ABC")
    svg = base64.b64decode(url.split(",", 1)[1]).decode("utf-8")

    assert svg.index('<rect width="100%" height="100%" fill="#ffffff"/>') < svg.index("<path ")
