import sqlite3
from pathlib import Path

import pytest

from jarbas.storage.db import Database
from jarbas.storage.widget_positions import WidgetPositionRepository
from jarbas.widgets.base import Widget
from jarbas.widgets.panel import WidgetPanel, fit_fraction


class FakeWidget(Widget):
    widget_id = "teste"
    title = "Teste"
    width = 280
    height = 200

    def __init__(self) -> None:
        self.opened = 0
        self.closed = 0

    def open(self) -> None:
        self.opened += 1

    def close(self) -> None:
        self.closed += 1


class BrokenWidget(Widget):
    widget_id = "quebrado"
    title = "Quebrado"

    def open(self) -> None:
        raise RuntimeError("falha de teste")


def _database(path: Path) -> tuple[Database, sqlite3.Connection]:
    db = Database(path / "jarbas.sqlite3")
    conn = db.connect()
    db.upgrade(conn)
    return db, conn


def _panel(conn: sqlite3.Connection, widgets: list[Widget]) -> WidgetPanel:
    return WidgetPanel(widgets, WidgetPositionRepository(conn), area=(800.0, 600.0))


def test_abre_e_fecha_widget(tmp_path: Path) -> None:
    _, conn = _database(tmp_path)
    widget = FakeWidget()
    panel = _panel(conn, [widget])

    panel.open("teste")
    assert panel.is_open("teste")
    assert widget.opened == 1

    panel.close("teste")
    assert not panel.is_open("teste")
    assert widget.closed == 1


def test_abrir_widget_ja_aberto_nao_cria_segunda_instancia(tmp_path: Path) -> None:
    _, conn = _database(tmp_path)
    widget = FakeWidget()
    panel = _panel(conn, [widget])

    panel.open("teste")
    panel.open("teste")

    assert panel.open_ids() == ["teste"]
    assert widget.opened == 1


def test_fechar_mantem_posicao_salva(tmp_path: Path) -> None:
    _, conn = _database(tmp_path)
    panel = _panel(conn, [FakeWidget()])
    panel.open("teste")
    panel.move("teste", 0.25, 0.5)

    panel.close("teste")

    assert panel.position("teste") == pytest.approx((0.25, 0.5))


def test_arrastar_grava_e_novo_painel_restaura(tmp_path: Path) -> None:
    _, conn = _database(tmp_path)
    panel = _panel(conn, [FakeWidget()])
    panel.open("teste")
    panel.move("teste", 0.1, 0.2)

    novo_painel = _panel(conn, [FakeWidget()])

    assert novo_painel.position("teste") == pytest.approx((0.1, 0.2))
    assert WidgetPositionRepository(conn).get("teste") == pytest.approx((0.1, 0.2))


def test_posicao_fora_da_area_e_ajustada_para_dentro(tmp_path: Path) -> None:
    _, conn = _database(tmp_path)
    repo = WidgetPositionRepository(conn)
    repo.set("teste", 0.99, 0.99)
    panel = WidgetPanel([FakeWidget()], repo, area=(400.0, 300.0))

    x, y = panel.position("teste")

    # O cartão de 280x200 precisa caber em 400x300.
    assert x == pytest.approx(1.0 - 280 / 400)
    assert y == pytest.approx(1.0 - 200 / 300)
    assert repo.get("teste") == pytest.approx((0.99, 0.99))


def test_close_all_fecha_todos_sem_apagar_posicoes(tmp_path: Path) -> None:
    _, conn = _database(tmp_path)
    primeiro = FakeWidget()
    panel = _panel(conn, [primeiro])
    panel.open("teste")
    panel.move("teste", 0.3, 0.3)

    panel.close_all()

    assert panel.open_ids() == []
    assert primeiro.closed == 1
    assert WidgetPositionRepository(conn).get("teste") == pytest.approx((0.3, 0.3))


def test_widget_com_falha_nao_derruba_o_painel(tmp_path: Path) -> None:
    _, conn = _database(tmp_path)
    saudavel = FakeWidget()
    panel = _panel(conn, [BrokenWidget(), saudavel])

    panel.open("quebrado")
    panel.open("teste")

    assert not panel.is_open("quebrado")
    assert panel.is_open("teste")
    assert "Quebrado" in panel.last_error


def test_widget_desconhecido_e_rejeitado(tmp_path: Path) -> None:
    _, conn = _database(tmp_path)
    panel = _panel(conn, [FakeWidget()])

    with pytest.raises(KeyError):
        panel.open("inexistente")


def test_migracao_3_cria_e_remove_tabela_de_posicoes(tmp_path: Path) -> None:
    db, conn = _database(tmp_path)

    assert db.downgrade(conn, target=2) == 2
    tabelas = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert "widget_positions" not in tabelas

    assert db.upgrade(conn, target=3) == 3
    tabelas = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert "widget_positions" in tabelas


def test_fit_fraction_sem_area_so_limita_entre_zero_e_um() -> None:
    assert fit_fraction(1.5, 100, 0) == 1.0
    assert fit_fraction(-0.2, 100, 0) == 0.0
