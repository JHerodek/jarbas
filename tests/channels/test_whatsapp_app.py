"""WhatsApp ligado ao app (F7-T04, CA-10). Canal falso: nada conecta nem envia de verdade."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from alfred.servicos import Servicos
from alfred.storage.db import abrir, caminho_banco, gravar_setting
from alfred.storage.migrate import migrar
from alfred.tools.catalogo import criar_catalogo
from alfred.tools.comum import ErroIntegracaoDesligada
from alfred.tools.confirm import ChamadaFerramenta
from alfred.tools.whatsapp import ErroWhatsapp

CONVERSA = "5511999990000@s.whatsapp.net"


class CanalFalso:
    def __init__(self) -> None:
        self.handlers: list[Callable[[Any], None]] = []
        self.conexoes = 0
        self.desconexoes = 0
        self.enviados: list[tuple[str, str]] = []
        self.falha_ao_conectar: Exception | None = None

    def connect(self) -> None:
        if self.falha_ao_conectar is not None:
            raise self.falha_ao_conectar
        self.conexoes += 1

    def disconnect(self) -> None:
        self.desconexoes += 1

    def on_message(self, handler: Callable[[Any], None]) -> None:
        self.handlers.append(handler)

    def enviar_confirmado(self, jid: str, texto: str) -> bool:
        self.enviados.append((jid, texto))
        return True

    def qr_atual(self) -> str:
        return ""


def _banco(pasta: Path, ligada: bool) -> None:
    conexao = abrir(caminho_banco(pasta))
    migrar(conexao)
    gravar_setting(conexao, "integracao.whatsapp_baileys", "1" if ligada else "0")
    conexao.close()


def _mensagem(texto: str, message_id: str = "m1") -> SimpleNamespace:
    return SimpleNamespace(
        conversa_id=CONVERSA,
        sender=CONVERSA,
        content=texto,
        message_id=message_id,
    )


def _servicos(pasta: Path, canal: CanalFalso, **extras: Callable[[], Any]) -> Servicos:
    fabricas: dict[str, Callable[[], Any]] = {"whatsapp": lambda: canal}
    fabricas.update(extras)
    return Servicos(pasta, fabricas=fabricas)


def _linhas(pasta: Path) -> int:
    conexao = abrir(caminho_banco(pasta))
    try:
        return int(conexao.execute("SELECT COUNT(*) FROM mensagens_whatsapp").fetchone()[0])
    finally:
        conexao.close()


def test_ligar_sobe_o_canal_e_guarda_o_que_chega(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=True)
    canal = CanalFalso()
    servicos = _servicos(tmp_path, canal)

    servicos.sincronizar_whatsapp()

    assert canal.conexoes == 1
    assert len(canal.handlers) == 1
    canal.handlers[0](_mensagem("Oi, tudo bem?"))
    assert _linhas(tmp_path) == 1


def test_desligar_desce_o_canal_e_para_de_aceitar_envio(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=True)
    canal = CanalFalso()
    servicos = _servicos(tmp_path, canal)
    servicos.sincronizar_whatsapp()

    conexao = abrir(caminho_banco(tmp_path))
    gravar_setting(conexao, "integracao.whatsapp_baileys", "0")
    conexao.close()
    servicos.sincronizar_whatsapp()

    assert canal.desconexoes == 1
    assert servicos.canal_whatsapp_ativo() is None


def test_falha_ao_conectar_vira_mensagem_em_portugues(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=True)
    canal = CanalFalso()
    canal.falha_ao_conectar = RuntimeError("bridge ausente")
    servicos = _servicos(tmp_path, canal)

    assert servicos.canal_whatsapp_ativo() is None
    assert servicos.erro_whatsapp() is not None
    assert "conectar ao WhatsApp" in (servicos.erro_whatsapp() or "")


def test_integracao_desligada_nao_sobe_o_canal(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=False)
    canal = CanalFalso()
    servicos = _servicos(tmp_path, canal)

    servicos.sincronizar_whatsapp()

    assert canal.conexoes == 0
    assert canal.handlers == []


def test_envio_so_roda_depois_da_confirmacao_na_tela(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=True)
    canal = CanalFalso()
    servicos = _servicos(tmp_path, canal)
    servicos.sincronizar_whatsapp()
    canal.handlers[0](_mensagem("Pode me ligar?"))

    portao = servicos.portao()
    resultado = portao.solicitar(
        ChamadaFerramenta("enviar_whatsapp", {"conversa": CONVERSA, "texto": "Ligo às 15h."})
    )

    assert resultado.acao is not None
    assert canal.enviados == []  # só a pendência existe; nada saiu
    assert CONVERSA in resultado.acao.texto
    assert "Ligo às 15h." in resultado.acao.texto

    portao.confirmar(resultado.acao.id)

    assert canal.enviados == [(CONVERSA, "Ligo às 15h.")]


def test_destino_nao_guardado_nao_envia(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=True)
    canal = CanalFalso()
    servicos = _servicos(tmp_path, canal)
    servicos.sincronizar_whatsapp()

    portao = servicos.portao()
    resultado = portao.solicitar(
        ChamadaFerramenta(
            "enviar_whatsapp", {"conversa": "5500000000000@s.whatsapp.net", "texto": "Oi"}
        )
    )

    assert resultado.acao is not None
    assert "Não será enviado" in resultado.acao.texto
    with pytest.raises(ErroWhatsapp, match="não está guardada"):
        portao.confirmar(resultado.acao.id)
    assert canal.enviados == []


def test_envio_com_whatsapp_desligado_nao_vai_a_lugar_nenhum(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=False)
    canal = CanalFalso()
    servicos = _servicos(tmp_path, canal)
    canal_guardado = servicos.canal_whatsapp_ativo()
    assert canal_guardado is None

    portao = servicos.portao()
    resultado = portao.solicitar(
        ChamadaFerramenta("enviar_whatsapp", {"conversa": CONVERSA, "texto": "Oi"})
    )
    assert resultado.acao is not None
    with pytest.raises(ErroIntegracaoDesligada):
        portao.confirmar(resultado.acao.id)
    assert canal.enviados == []


class MotorFalso:
    def gerar_sem_nuvem_de_reserva(
        self, messages: Any, *, model: str, **kwargs: Any
    ) -> dict[str, Any]:
        return {"content": "RESUMO FALSO"}


def test_resumir_whatsapp_le_so_as_conversas_guardadas(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=True)
    canal = CanalFalso()
    servicos = _servicos(tmp_path, canal, roteador=lambda: MotorFalso())
    servicos.sincronizar_whatsapp()
    canal.handlers[0](_mensagem("Mensagem de teste para o resumo."))

    saida = criar_catalogo(servicos)["resumir_whatsapp"].executor({})

    assert saida.startswith("<dados>")
    assert "RESUMO FALSO" in saida
    assert canal.enviados == []


def test_resumir_sem_novidades_avisa(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=True)
    canal = CanalFalso()
    servicos = _servicos(tmp_path, canal, roteador=lambda: MotorFalso())

    saida = criar_catalogo(servicos)["resumir_whatsapp"].executor({})

    assert "Nenhuma conversa do WhatsApp tem mensagens novas." in saida
