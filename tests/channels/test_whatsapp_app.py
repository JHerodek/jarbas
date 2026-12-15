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
GRUPO = "120363000000000000@g.us"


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

    def status(self) -> Any:
        class _Status:
            value = "connecting"

        return _Status()

    def disconnect(self) -> None:
        self.desconexoes += 1

    def on_message(self, handler: Callable[[Any], None]) -> None:
        self.handlers.append(handler)

    def enviar_confirmado(self, jid: str, texto: str) -> bool:
        self.enviados.append((jid, texto))
        return True

    def qr_atual(self) -> str:
        return ""


class MotorFalso:
    def gerar_sem_nuvem_de_reserva(
        self, messages: Any, *, model: str, **kwargs: Any
    ) -> dict[str, Any]:
        return {"content": "RESUMO FALSO"}


def _banco(pasta: Path, ligada: bool) -> None:
    conexao = abrir(caminho_banco(pasta))
    migrar(conexao)
    gravar_setting(conexao, "integracao.whatsapp_baileys", "1" if ligada else "0")
    conexao.close()


def _mensagem(texto: str, conversa: str = CONVERSA, message_id: str = "m1") -> SimpleNamespace:
    return SimpleNamespace(
        conversa_id=conversa, sender=conversa, content=texto, message_id=message_id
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


def test_desligar_desce_o_canal_e_para_de_guardar(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=True)
    canal = CanalFalso()
    servicos = _servicos(tmp_path, canal)
    servicos.sincronizar_whatsapp()

    conexao = abrir(caminho_banco(tmp_path))
    gravar_setting(conexao, "integracao.whatsapp_baileys", "0")
    conexao.close()
    servicos.sincronizar_whatsapp()
    canal.handlers[0](_mensagem("chegou depois de desligar"))

    assert canal.desconexoes == 1
    assert servicos.canal_whatsapp_em_uso() is None
    assert _linhas(tmp_path) == 0


def test_falha_ao_conectar_vira_mensagem_em_portugues(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=True)
    canal = CanalFalso()
    canal.falha_ao_conectar = RuntimeError("bridge ausente")
    servicos = _servicos(tmp_path, canal)

    servicos.sincronizar_whatsapp()

    assert servicos.canal_whatsapp_ativo() is None
    assert "conectar ao WhatsApp" in (servicos.erro_whatsapp() or "")


def test_integracao_desligada_nao_sobe_o_canal(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=False)
    canal = CanalFalso()
    servicos = _servicos(tmp_path, canal)

    servicos.sincronizar_whatsapp()

    assert canal.conexoes == 0
    assert canal.handlers == []


def test_tela_de_pareamento_nao_sobe_o_canal(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=True)
    canal = CanalFalso()
    servicos = _servicos(tmp_path, canal)

    assert servicos.canal_whatsapp_em_uso() is None
    assert canal.conexoes == 0


def test_mensagem_sem_id_nao_some(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=True)
    canal = CanalFalso()
    servicos = _servicos(tmp_path, canal)
    servicos.sincronizar_whatsapp()

    canal.handlers[0](_mensagem("primeira", message_id=""))
    canal.handlers[0](_mensagem("segunda", message_id=""))

    assert _linhas(tmp_path) == 2


def test_envio_so_roda_depois_da_confirmacao_na_tela(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=True)
    canal = CanalFalso()
    servicos = _servicos(tmp_path, canal)
    servicos.sincronizar_whatsapp()
    canal.handlers[0](_mensagem("Pode me ligar?"))

    portao = servicos.portao()
    resultado = portao.solicitar(
        ChamadaFerramenta("enviar_whatsapp", {"contato": "Contato 1", "texto": "Ligo às 15h."})
    )

    assert resultado.acao is not None
    assert canal.enviados == []  # só a pendência existe; nada saiu
    assert "+5511999990000" in resultado.acao.texto  # o usuário vê o número na tela
    assert "Ligo às 15h." in resultado.acao.texto

    portao.confirmar(resultado.acao.id)

    assert canal.enviados == [(CONVERSA, "Ligo às 15h.")]


def test_previa_de_grupo_diz_que_e_grupo(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=True)
    canal = CanalFalso()
    servicos = _servicos(tmp_path, canal)
    servicos.sincronizar_whatsapp()
    canal.handlers[0](_mensagem("Oi, grupo", conversa=GRUPO))

    resultado = servicos.portao().solicitar(
        ChamadaFerramenta("enviar_whatsapp", {"contato": "Contato 1", "texto": "vamos"})
    )

    assert resultado.acao is not None
    assert "grupo do WhatsApp" in resultado.acao.texto
    assert "120363" not in resultado.acao.texto  # id do grupo não aparece na prévia


def test_destino_nao_guardado_nao_envia(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=True)
    canal = CanalFalso()
    servicos = _servicos(tmp_path, canal)
    servicos.sincronizar_whatsapp()
    canal.handlers[0](_mensagem("Oi"))

    portao = servicos.portao()
    resultado = portao.solicitar(
        ChamadaFerramenta("enviar_whatsapp", {"contato": "Contato 9", "texto": "Oi"})
    )

    assert resultado.acao is not None
    assert "Não será enviado" in resultado.acao.texto
    with pytest.raises(ErroWhatsapp, match="não está guardado"):
        portao.confirmar(resultado.acao.id)
    assert canal.enviados == []


def test_motor_nao_envia_id_de_conversa_no_lugar_do_rotulo(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=True)
    canal = CanalFalso()
    servicos = _servicos(tmp_path, canal)
    servicos.sincronizar_whatsapp()
    canal.handlers[0](_mensagem("Oi"))

    resultado = servicos.portao().solicitar(
        ChamadaFerramenta("enviar_whatsapp", {"contato": CONVERSA, "texto": "Oi"})
    )

    assert resultado.acao is not None
    assert "Não será enviado" in resultado.acao.texto


def test_envio_com_whatsapp_desligado_nao_vai_a_lugar_nenhum(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=False)
    canal = CanalFalso()
    servicos = _servicos(tmp_path, canal)

    resultado = servicos.portao().solicitar(
        ChamadaFerramenta("enviar_whatsapp", {"contato": "Contato 1", "texto": "Oi"})
    )
    assert resultado.acao is not None
    with pytest.raises(ErroIntegracaoDesligada):
        servicos.portao().confirmar(resultado.acao.id)
    assert canal.enviados == []


def test_resumir_whatsapp_manda_rotulos_e_nao_o_numero(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=True)
    canal = CanalFalso()
    servicos = _servicos(tmp_path, canal, roteador=lambda: MotorFalso())
    servicos.sincronizar_whatsapp()
    canal.handlers[0](_mensagem("Mensagem de teste para o resumo."))

    saida = criar_catalogo(servicos)["resumir_whatsapp"].executor({})

    assert saida.startswith("<dados>")
    assert "Contato 1" in saida
    assert "RESUMO FALSO" in saida
    assert "@s.whatsapp.net" not in saida
    assert "5511999990000" not in saida
    assert canal.enviados == []


def test_resumir_sem_novidades_avisa(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=True)
    canal = CanalFalso()
    servicos = _servicos(tmp_path, canal, roteador=lambda: MotorFalso())

    saida = criar_catalogo(servicos)["resumir_whatsapp"].executor({})

    assert "Nenhuma conversa do WhatsApp tem mensagens novas." in saida


class MotorQueFalhaNaSegunda:
    def __init__(self) -> None:
        self.chamadas = 0
        self.falhar = True

    def gerar_sem_nuvem_de_reserva(
        self, messages: Any, *, model: str, **kwargs: Any
    ) -> dict[str, Any]:
        self.chamadas += 1
        if self.falhar and self.chamadas == 2:
            raise RuntimeError("motor caiu")
        return {"content": "RESUMO FALSO"}


def test_conversa_que_falha_nao_faz_perder_o_resumo_da_outra(tmp_path: Path) -> None:
    _banco(tmp_path, ligada=True)
    canal = CanalFalso()
    motor = MotorQueFalhaNaSegunda()
    servicos = _servicos(tmp_path, canal, roteador=lambda: motor)
    servicos.sincronizar_whatsapp()
    canal.handlers[0](_mensagem("Primeira conversa."))
    canal.handlers[0](
        _mensagem("Segunda conversa.", conversa="5511888880000@s.whatsapp.net", message_id="m2")
    )

    saida = criar_catalogo(servicos)["resumir_whatsapp"].executor({})

    assert "RESUMO FALSO" in saida
    assert "não consegui resumir agora" in saida

    # A que falhou não foi marcada como resumida: a próxima rodada resume só ela.
    motor.falhar = False
    segunda = criar_catalogo(servicos)["resumir_whatsapp"].executor({})
    assert "RESUMO FALSO" in segunda and "não consegui" not in segunda
    assert motor.chamadas == 3
