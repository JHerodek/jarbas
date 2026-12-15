"""Testes de `alfred.node_embutido`: o Node do instalador entra no PATH do servidor."""

import os
from pathlib import Path

from alfred.node_embutido import garantir_node_no_path, pasta_do_node_embutido


def _instalacao(raiz: Path) -> Path:
    python = raiz / ".venv" / "Scripts" / "python.exe"
    python.parent.mkdir(parents=True)
    python.write_text("x")
    node = raiz / "node"
    node.mkdir()
    (node / "node.exe").write_text("x")
    return python


def test_acha_o_node_ao_lado_do_ambiente_virtual(tmp_path: Path) -> None:
    python = _instalacao(tmp_path)

    assert pasta_do_node_embutido(python) == tmp_path / "node"


def test_sem_node_embutido_nao_mexe_no_path(tmp_path: Path) -> None:
    python = tmp_path / ".venv" / "Scripts" / "python.exe"
    python.parent.mkdir(parents=True)
    ambiente = {"PATH": "C:/qualquer"}

    assert garantir_node_no_path(ambiente, python) is None
    assert ambiente == {"PATH": "C:/qualquer"}


def test_poe_o_node_na_frente_do_path_uma_so_vez(tmp_path: Path) -> None:
    python = _instalacao(tmp_path)
    ambiente = {"PATH": "C:/qualquer"}

    garantir_node_no_path(ambiente, python)
    garantir_node_no_path(ambiente, python)

    partes = ambiente["PATH"].split(os.pathsep)
    assert partes[0] == str(tmp_path / "node")
    assert partes.count(str(tmp_path / "node")) == 1


def test_respeita_a_grafia_path_do_windows(tmp_path: Path) -> None:
    python = _instalacao(tmp_path)
    ambiente = {"Path": "C:/qualquer"}

    garantir_node_no_path(ambiente, python)

    assert list(ambiente) == ["Path"]
    assert ambiente["Path"].startswith(str(tmp_path / "node"))
