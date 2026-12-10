import os
from pathlib import Path

import pytest

from jarbas.tools.files import build_file_tools
from jarbas.tools.registry import ToolError, ToolRegistry


@pytest.fixture
def setup_dirs(tmp_path: Path) -> tuple[Path, Path]:
    permitida = tmp_path / "permitida"
    fora = tmp_path / "fora"
    permitida.mkdir()
    fora.mkdir()
    (permitida / "notas.txt").write_text("oi", encoding="utf-8")
    (fora / "segredo.txt").write_text("não pode ler", encoding="utf-8")
    return permitida, fora


def _registry(permitida: Path) -> ToolRegistry:
    return build_file_tools(ToolRegistry(), [permitida])


def test_uso_valido_lista_le_e_grava(setup_dirs: tuple[Path, Path]) -> None:
    permitida, _ = setup_dirs
    registry = _registry(permitida)

    assert registry.call("list_dir", {"path": str(permitida)}) == ["notas.txt"]
    assert registry.call("read_file", {"path": "notas.txt"}) == "oi"
    registry.call("write_file", {"path": "sub/nova.txt", "content": "olá"})
    assert (permitida / "sub" / "nova.txt").read_text(encoding="utf-8") == "olá"


def test_caminho_absoluto_fora_e_recusado(setup_dirs: tuple[Path, Path]) -> None:
    permitida, fora = setup_dirs
    registry = _registry(permitida)

    with pytest.raises(ToolError, match="fora das pastas permitidas"):
        registry.call("read_file", {"path": str(fora / "segredo.txt")})


def test_dois_pontos_saindo_da_pasta_sao_recusados(setup_dirs: tuple[Path, Path]) -> None:
    permitida, _ = setup_dirs
    registry = _registry(permitida)

    with pytest.raises(ToolError, match="fora das pastas permitidas"):
        registry.call("read_file", {"path": "../fora/segredo.txt"})
    with pytest.raises(ToolError, match="fora das pastas permitidas"):
        registry.call("write_file", {"path": "../escapou.txt", "content": "x"})
    assert not (permitida.parent / "escapou.txt").exists()


def test_link_simbolico_para_fora_e_recusado(setup_dirs: tuple[Path, Path]) -> None:
    permitida, fora = setup_dirs
    link = permitida / "atalho.txt"
    try:
        os.symlink(fora / "segredo.txt", link)
    except (OSError, NotImplementedError):
        pytest.skip("sistema sem permissão para criar links simbólicos")
    registry = _registry(permitida)

    with pytest.raises(ToolError, match="fora das pastas permitidas"):
        registry.call("read_file", {"path": "atalho.txt"})
    with pytest.raises(ToolError, match="fora das pastas permitidas"):
        registry.call("write_file", {"path": "atalho.txt", "content": "x"})
    assert (fora / "segredo.txt").read_text(encoding="utf-8") == "não pode ler"


def test_sem_pastas_permitidas_nada_e_acessivel(setup_dirs: tuple[Path, Path]) -> None:
    permitida, _ = setup_dirs
    registry = build_file_tools(ToolRegistry(), [])

    with pytest.raises(ToolError, match="nenhuma pasta permitida"):
        registry.call("list_dir", {"path": str(permitida)})


def test_arquivo_inexistente_e_pasta_como_arquivo_sao_recusados(
    setup_dirs: tuple[Path, Path],
) -> None:
    permitida, _ = setup_dirs
    registry = _registry(permitida)

    with pytest.raises(ToolError, match="não encontrado"):
        registry.call("read_file", {"path": "nao-existe.txt"})
    with pytest.raises(ToolError, match="é uma pasta"):
        registry.call("write_file", {"path": ".", "content": "x"})
