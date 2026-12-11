"""AC002 e AC003: abrir pasta e arquivo só dentro das pastas permitidas; buscar por nome."""

from pathlib import Path

import pytest

from jarbas.tools.desktop_open import build_desktop_open_tools
from jarbas.tools.registry import ToolError, ToolRegistry


@pytest.fixture
def pasta(tmp_path: Path) -> Path:
    root = tmp_path / "Permitida"
    (root / "Relatórios").mkdir(parents=True)
    (root / "Relatórios" / "orcamento-2026.xlsx").write_bytes(b"x")
    (root / "Relatórios" / "ata reunião.docx").write_bytes(b"x")
    (root / "apresentacao.pptx").write_bytes(b"x")
    (root / "instalador.exe").write_bytes(b"x")
    (root / "script.ps1").write_text("x", encoding="utf-8")
    (root / "notas.txt").write_text("x", encoding="utf-8")
    return root


def _registry(folders: list[Path], opened: list[Path]) -> ToolRegistry:
    registry = build_desktop_open_tools(ToolRegistry(), folders, opener=opened.append)
    return registry


def test_abre_arquivo_permitido_dentro_da_pasta(pasta: Path) -> None:
    opened: list[Path] = []
    registry = _registry([pasta], opened)

    resposta = registry.call("open_path", {"path": "Relatórios/orcamento-2026.xlsx"})

    assert opened == [(pasta / "Relatórios" / "orcamento-2026.xlsx").resolve()]
    assert "orcamento-2026.xlsx" in resposta
    assert str(pasta) not in resposta  # sem caminho absoluto na resposta ao motor


def test_abre_pasta_permitida(pasta: Path) -> None:
    opened: list[Path] = []
    registry = _registry([pasta], opened)

    resposta = registry.call("open_path", {"path": "Relatórios"})

    assert opened == [(pasta / "Relatórios").resolve()]
    assert resposta == "Abri a pasta Relatórios."


def test_recusa_caminho_com_ponto_ponto_para_fora(pasta: Path) -> None:
    opened: list[Path] = []
    registry = _registry([pasta], opened)

    with pytest.raises(ToolError, match="fora das pastas permitidas"):
        registry.call("open_path", {"path": "../segredo.txt"})
    assert opened == []


def test_recusa_link_simbolico_que_sai_da_pasta(pasta: Path, tmp_path: Path) -> None:
    fora = tmp_path / "fora"
    fora.mkdir()
    (fora / "dados.txt").write_text("x", encoding="utf-8")
    (pasta / "atalho").symlink_to(fora / "dados.txt")
    opened: list[Path] = []
    registry = _registry([pasta], opened)

    with pytest.raises(ToolError, match="fora das pastas permitidas"):
        registry.call("open_path", {"path": "atalho"})
    assert opened == []


@pytest.mark.parametrize("nome", ["instalador.exe", "script.ps1"])
def test_recusa_executaveis_e_scripts(pasta: Path, nome: str) -> None:
    opened: list[Path] = []
    registry = _registry([pasta], opened)

    with pytest.raises(ToolError, match="não abre"):
        registry.call("open_path", {"path": nome})
    assert opened == []


def test_arquivo_inexistente_e_recusado(pasta: Path) -> None:
    registry = _registry([pasta], [])

    with pytest.raises(ToolError, match="não encontrado"):
        registry.call("open_path", {"path": "nao-existe.pdf"})


def test_busca_por_nome_sem_acento_nem_maiuscula(pasta: Path) -> None:
    registry = _registry([pasta], [])

    achados = registry.call("find_documents", {"name": "ORCAMENTO", "kind": "excel"})

    assert achados == ["Permitida/Relatórios/orcamento-2026.xlsx"]


def test_busca_filtra_pelo_tipo(pasta: Path) -> None:
    registry = _registry([pasta], [])

    assert registry.call("find_documents", {"name": "a", "kind": "powerpoint"}) == [
        "Permitida/apresentacao.pptx"
    ]
    assert registry.call("find_documents", {"name": "ata", "kind": "word"}) == [
        "Permitida/Relatórios/ata reunião.docx"
    ]
    assert registry.call("find_documents", {"name": "instalador", "kind": "any"}) == []


def test_busca_devolve_so_caminho_relativo_e_nao_sai_da_pasta(pasta: Path, tmp_path: Path) -> None:
    fora = tmp_path / "fora"
    fora.mkdir()
    (fora / "segredo-orcamento.xlsx").write_bytes(b"x")
    (pasta / "link-orcamento.xlsx").symlink_to(fora / "segredo-orcamento.xlsx")
    registry = _registry([pasta], [])

    achados = registry.call("find_documents", {"name": "orcamento", "kind": "excel"})

    assert achados == ["Permitida/Relatórios/orcamento-2026.xlsx"]
    assert all(str(tmp_path) not in item for item in achados)


def test_busca_recusa_tipo_desconhecido_e_nome_vazio(pasta: Path) -> None:
    registry = _registry([pasta], [])

    with pytest.raises(ToolError, match="tipo desconhecido"):
        registry.call("find_documents", {"name": "x", "kind": "exe"})
    with pytest.raises(ToolError, match="nome"):
        registry.call("find_documents", {"name": "  ", "kind": "any"})


def test_sem_pasta_permitida_nada_abre(tmp_path: Path) -> None:
    registry = _registry([], [])

    with pytest.raises(ToolError, match="nenhuma pasta permitida"):
        registry.call("open_path", {"path": "x.pdf"})
