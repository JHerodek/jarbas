"""Testes do executor de migrações: up, down, idempotência e rollback em banco temporário."""

import sqlite3
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest

from alfred.storage import db, migrate
from alfred.storage.migrate import Migracao


@pytest.fixture
def conexao(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    conexao = db.abrir(tmp_path / "teste.sqlite")
    yield conexao
    conexao.close()


def tabelas(conexao: sqlite3.Connection) -> set[str]:
    linhas = conexao.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    return {linha[0] for linha in linhas}


def migracao_falsa(
    versao: int,
    up: Callable[[sqlite3.Connection], None],
    down: Callable[[sqlite3.Connection], None],
) -> Migracao:
    modulo = SimpleNamespace(up=up, down=down)
    return Migracao(versao, f"falsa_{versao}", modulo)  # type: ignore[arg-type]


def test_descobre_a_migracao_0001_settings() -> None:
    migracoes = migrate.descobrir_migracoes()

    assert [(m.versao, m.nome) for m in migracoes] == [
        (1, "settings"),
        (2, "offline_queue"),
        (3, "meeting_summaries"),
        (4, "teams_summary_state"),
        (5, "whatsapp_messages"),
        (6, "automations"),
        (7, "rotulos_conversa_whatsapp"),
        (8, "automation_result"),
    ]


def test_migrar_aplica_up_e_registra_a_versao(conexao: sqlite3.Connection) -> None:
    aplicadas = migrate.migrar(conexao)

    assert aplicadas == [1, 2, 3, 4, 5, 6, 7, 8]
    assert {
        "settings",
        "fila_offline",
        "resumos_reuniao",
        "estado_resumo_teams",
        "mensagens_whatsapp",
        "estado_resumo_whatsapp",
        "automacoes",
        "schema_version",
    } <= tabelas(conexao)
    assert migrate.versao_atual(conexao) == 8


def test_migrar_e_idempotente(conexao: sqlite3.Connection) -> None:
    migrate.migrar(conexao)

    assert migrate.migrar(conexao) == []
    assert migrate.versao_atual(conexao) == 8


def test_reverter_aplica_down_e_zera_a_versao(conexao: sqlite3.Connection) -> None:
    migrate.migrar(conexao)

    revertidas = migrate.reverter(conexao, alvo=0)

    assert revertidas == [8, 7, 6, 5, 4, 3, 2, 1]
    assert "settings" not in tabelas(conexao)
    assert "fila_offline" not in tabelas(conexao)
    assert "resumos_reuniao" not in tabelas(conexao)
    assert "estado_resumo_teams" not in tabelas(conexao)
    assert "mensagens_whatsapp" not in tabelas(conexao)
    assert "estado_resumo_whatsapp" not in tabelas(conexao)
    assert "automacoes" not in tabelas(conexao)
    assert migrate.versao_atual(conexao) == 0


def test_reverter_sem_nada_aplicado_nao_faz_nada(conexao: sqlite3.Connection) -> None:
    assert migrate.reverter(conexao) == []
    assert migrate.versao_atual(conexao) == 0


def test_migrar_de_novo_depois_de_reverter(conexao: sqlite3.Connection) -> None:
    migrate.migrar(conexao)
    migrate.reverter(conexao)

    assert migrate.migrar(conexao) == [1, 2, 3, 4, 5, 6, 7, 8]
    assert "settings" in tabelas(conexao)


def test_reverter_com_alvo_negativo_e_erro(conexao: sqlite3.Connection) -> None:
    with pytest.raises(ValueError):
        migrate.reverter(conexao, alvo=-1)


def test_alvo_limita_quantas_migracoes_sobem(
    conexao: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    def criar(nome: str) -> Callable[[sqlite3.Connection], None]:
        return lambda c: c.execute(f"CREATE TABLE {nome} (id INTEGER)")

    def apagar(nome: str) -> Callable[[sqlite3.Connection], None]:
        return lambda c: c.execute(f"DROP TABLE {nome}")

    falsas = [
        migracao_falsa(1, criar("t1"), apagar("t1")),
        migracao_falsa(2, criar("t2"), apagar("t2")),
        migracao_falsa(3, criar("t3"), apagar("t3")),
    ]
    monkeypatch.setattr(migrate, "descobrir_migracoes", lambda: falsas)

    assert migrate.migrar(conexao, alvo=2) == [1, 2]
    assert {"t1", "t2"} <= tabelas(conexao)
    assert "t3" not in tabelas(conexao)
    assert migrate.reverter(conexao, alvo=0) == [2, 1]
    assert migrate.versao_atual(conexao) == 0


def test_falha_no_up_desfaz_a_transacao_inteira(
    conexao: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    def up_que_falha(c: sqlite3.Connection) -> None:
        c.execute("CREATE TABLE parcial (id INTEGER)")
        raise RuntimeError("falha de teste")

    monkeypatch.setattr(
        migrate,
        "descobrir_migracoes",
        lambda: [migracao_falsa(1, up_que_falha, lambda c: None)],
    )

    with pytest.raises(RuntimeError, match="falha de teste"):
        migrate.migrar(conexao)

    assert "parcial" not in tabelas(conexao)
    assert migrate.versao_atual(conexao) == 0


def test_numero_repetido_e_erro(
    conexao: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    modulo_vazio = SimpleNamespace(up=lambda c: None, down=lambda c: None)
    nomes = [SimpleNamespace(name="0001_a"), SimpleNamespace(name="0001_b")]
    monkeypatch.setattr(migrate.pkgutil, "iter_modules", lambda caminho: nomes)
    monkeypatch.setattr(
        migrate.importlib,
        "import_module",
        lambda nome: SimpleNamespace(__path__=[], **vars(modulo_vazio)),
    )

    with pytest.raises(ValueError, match="mesmo número"):
        migrate.descobrir_migracoes()


def test_gravar_e_ler_settings(conexao: sqlite3.Connection) -> None:
    migrate.migrar(conexao)

    db.gravar_setting(conexao, "GEMINI_API_KEY", "primeira")
    db.gravar_setting(conexao, "GEMINI_API_KEY", "segunda")
    db.gravar_setting(conexao, "pasta_onedrive", "C:/OneDrive/Alfred")

    assert db.ler_settings(conexao) == {
        "GEMINI_API_KEY": "segunda",
        "pasta_onedrive": "C:/OneDrive/Alfred",
    }


def test_caminho_do_banco_usa_a_pasta_informada(tmp_path: Path) -> None:
    assert db.caminho_banco(tmp_path) == tmp_path / "alfred.sqlite"


def test_caminho_do_banco_padrao_usa_a_pasta_de_dados(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(db.config, "pasta_dados", lambda: tmp_path)

    assert db.caminho_banco() == tmp_path / "alfred.sqlite"


def test_abrir_cria_a_pasta_do_banco(tmp_path: Path) -> None:
    caminho = tmp_path / "nova" / "pasta" / "alfred.sqlite"

    conexao = db.abrir(caminho)
    conexao.close()

    assert caminho.exists()
