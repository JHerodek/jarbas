"""Testes do armazenamento das mensagens do WhatsApp: guardar, retenção e handler do canal."""

import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from alfred.connectors import whatsapp_store
from alfred.connectors.whatsapp_store import (
    RETENCAO_PADRAO_DIAS,
    MensagemRecebida,
    apagar_vencidas,
    guardar,
    ligar_ao_canal,
    mensagens_depois,
    retencao_dias,
)
from alfred.storage import db, migrate


@pytest.fixture
def conexao(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    conexao = db.abrir(tmp_path / "teste.sqlite")
    migrate.migrar(conexao)
    yield conexao
    conexao.close()


def _mensagem(
    texto: str = "Oi", message_id: str = "M1", conversa: str = "55@s"
) -> MensagemRecebida:
    return MensagemRecebida(
        conversa_id=conversa,
        remetente="5511999990000",
        texto=texto,
        message_id=message_id,
        recebido_em=datetime.now(UTC).isoformat(),
    )


def test_guarda_a_mensagem_e_nao_duplica_o_mesmo_id(conexao: sqlite3.Connection) -> None:
    assert guardar(conexao, _mensagem(message_id="M1")) is True
    assert guardar(conexao, _mensagem(message_id="M1")) is False

    assert len(mensagens_depois(conexao, "55@s", 0)) == 1


def test_mensagem_sem_id_nao_e_descartada_como_duplicada(conexao: sqlite3.Connection) -> None:
    guardar(conexao, _mensagem(message_id=""))
    guardar(conexao, _mensagem(message_id=""))

    assert len(mensagens_depois(conexao, "55@s", 0)) == 2


def test_mensagem_vazia_nao_e_guardada(conexao: sqlite3.Connection) -> None:
    assert guardar(conexao, _mensagem(texto="   ")) is False
    assert mensagens_depois(conexao, "55@s", 0) == []


def test_mensagens_depois_respeita_o_ponto_e_a_conversa(conexao: sqlite3.Connection) -> None:
    guardar(conexao, _mensagem(texto="a", message_id="A"))
    guardar(conexao, _mensagem(texto="b", message_id="B"))
    guardar(conexao, _mensagem(texto="outra", message_id="C", conversa="99@s"))

    depois_do_primeiro = mensagens_depois(conexao, "55@s", 1)

    assert [m.texto for _, m in depois_do_primeiro] == ["b"]


def test_retencao_padrao_e_30_dias(conexao: sqlite3.Connection) -> None:
    assert retencao_dias(conexao) == RETENCAO_PADRAO_DIAS == 30


@pytest.mark.parametrize("valor", ["abc", "0", "-5", ""])
def test_retencao_invalida_volta_ao_padrao(conexao: sqlite3.Connection, valor: str) -> None:
    db.gravar_setting(conexao, whatsapp_store.CHAVE_RETENCAO, valor)

    assert retencao_dias(conexao) == 30


def test_retencao_configurada_e_lida(conexao: sqlite3.Connection) -> None:
    db.gravar_setting(conexao, whatsapp_store.CHAVE_RETENCAO, "7")

    assert retencao_dias(conexao) == 7


def test_apaga_so_as_mensagens_alem_da_retencao(conexao: sqlite3.Connection) -> None:
    agora = datetime(2026, 12, 14, tzinfo=UTC)
    velha = MensagemRecebida("55@s", "1", "antiga", "V", (agora - timedelta(days=31)).isoformat())
    recente = MensagemRecebida("55@s", "1", "nova", "N", (agora - timedelta(days=29)).isoformat())
    guardar(conexao, velha)
    guardar(conexao, recente)

    apagadas = apagar_vencidas(conexao, agora)

    assert apagadas == 1
    assert [m.texto for _, m in mensagens_depois(conexao, "55@s", 0)] == ["nova"]


def test_retencao_configurada_muda_o_corte(conexao: sqlite3.Connection) -> None:
    agora = datetime(2026, 12, 14, tzinfo=UTC)
    db.gravar_setting(conexao, whatsapp_store.CHAVE_RETENCAO, "7")
    guardar(
        conexao,
        MensagemRecebida("55@s", "1", "dez dias", "X", (agora - timedelta(days=10)).isoformat()),
    )

    assert apagar_vencidas(conexao, agora) == 1


class _CanalFalso:
    def __init__(self) -> None:
        self.handlers: list[Any] = []

    def on_message(self, handler: Any) -> None:
        self.handlers.append(handler)


def test_handler_do_canal_guarda_a_mensagem_recebida(conexao: sqlite3.Connection) -> None:
    canal = _CanalFalso()
    ligar_ao_canal(canal, conexao)

    class _Recebida:
        sender = "5511999990000"
        content = "Oi, tudo bem?"
        message_id = "MSG1"
        conversa_id = "5511999990000@s.whatsapp.net"

    for handler in canal.handlers:
        handler(_Recebida())

    guardadas = mensagens_depois(conexao, "5511999990000@s.whatsapp.net", 0)
    assert [m.texto for _, m in guardadas] == ["Oi, tudo bem?"]
    assert guardadas[0][1].message_id == "MSG1"
