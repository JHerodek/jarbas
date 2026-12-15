"""Fila de pedidos offline: enfileirar, processar com e sem rede, falhas e avisos."""

import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from alfred.engines.offline_queue import (
    ESTADO_CONCLUIDO,
    ESTADO_FALHOU,
    ESTADO_PENDENTE,
    FilaOffline,
)
from alfred.storage import db
from alfred.storage.migrate import migrar, reverter


@pytest.fixture
def conexao(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    conexao = db.abrir(tmp_path / "fila.sqlite")
    migrar(conexao)
    yield conexao
    conexao.close()


def test_enfileira_e_lista_pendentes_em_ordem(conexao: sqlite3.Connection) -> None:
    fila = FilaOffline(conexao)
    primeiro = fila.enfileirar("outlook.ler", {"pasta": "Caixa de Entrada"})
    segundo = fila.enfileirar("teams.ler", {"chat": "equipe"})

    pendentes = fila.pendentes()

    assert [p.id for p in pendentes] == [primeiro, segundo]
    assert pendentes[0].carga == {"pasta": "Caixa de Entrada"}
    assert fila.estado_de(primeiro) == ESTADO_PENDENTE


def test_sem_rede_nada_roda(conexao: sqlite3.Connection) -> None:
    fila = FilaOffline(conexao)
    fila.enfileirar("outlook.ler", {})
    chamadas: list[str] = []

    resumo = fila.processar(lambda tipo, _c: chamadas.append(tipo), rede_disponivel=False)

    assert chamadas == []
    assert resumo.concluidos == 0
    assert resumo.aviso is None
    assert len(fila.pendentes()) == 1


def test_com_rede_roda_os_pedidos_e_avisa(conexao: sqlite3.Connection) -> None:
    fila = FilaOffline(conexao)
    primeiro = fila.enfileirar("outlook.ler", {"n": 1})
    segundo = fila.enfileirar("teams.ler", {"n": 2})
    chamadas: list[tuple[str, dict[str, Any]]] = []

    resumo = fila.processar(lambda t, c: chamadas.append((t, c)), rede_disponivel=True)

    assert chamadas == [("outlook.ler", {"n": 1}), ("teams.ler", {"n": 2})]
    assert fila.estado_de(primeiro) == ESTADO_CONCLUIDO
    assert fila.estado_de(segundo) == ESTADO_CONCLUIDO
    assert resumo.concluidos == 2
    assert resumo.aviso == "2 pedido(s) feito(s) offline foram enviados agora."


def test_falha_fica_pendente_e_vira_falhou_na_terceira_tentativa(
    conexao: sqlite3.Connection,
) -> None:
    fila = FilaOffline(conexao)
    pedido = fila.enfileirar("outlook.ler", {})

    def sempre_falha(_t: str, _c: dict[str, Any]) -> None:
        raise RuntimeError("serviço indisponível")

    primeira = fila.processar(sempre_falha, rede_disponivel=True)
    assert primeira.falhas == 1
    assert fila.estado_de(pedido) == ESTADO_PENDENTE

    fila.processar(sempre_falha, rede_disponivel=True)
    fila.processar(sempre_falha, rede_disponivel=True)
    assert fila.estado_de(pedido) == ESTADO_FALHOU


def test_migracao_0002_cria_e_remove_a_tabela(conexao: sqlite3.Connection) -> None:
    tabela = "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'fila_offline'"
    assert conexao.execute(tabela).fetchone() is not None

    reverter(conexao, alvo=1)
    assert conexao.execute(tabela).fetchone() is None

    migrar(conexao)
    assert conexao.execute(tabela).fetchone() is not None


def test_falha_definitiva_vira_aviso_sem_vazar_a_carga(conexao: sqlite3.Connection) -> None:
    fila = FilaOffline(conexao)
    fila.enfileirar("outlook.ler", {"texto": "segredo do usuário"})

    def sempre_falha(_t: str, _c: dict[str, Any]) -> None:
        raise RuntimeError("serviço indisponível")

    avisos: list[str] = []
    for _ in range(3):
        avisos += list(fila.processar(sempre_falha, rede_disponivel=True).resultados)

    assert len(avisos) == 1
    assert "outlook.ler" in avisos[0] and "segredo" not in avisos[0]


def test_carga_corrompida_nao_bloqueia_os_outros_pedidos(conexao: sqlite3.Connection) -> None:
    fila = FilaOffline(conexao)
    ruim = fila.enfileirar("a", {})
    bom = fila.enfileirar("b", {})
    conexao.execute("UPDATE fila_offline SET carga = ? WHERE id = ?", ("{não é json", ruim))

    resumo = fila.processar(lambda t, c: f"{t} feito", rede_disponivel=True)

    assert resumo.concluidos == 1
    assert fila.estado_de(bom) == ESTADO_CONCLUIDO
    assert fila.estado_de(ruim) == ESTADO_FALHOU
