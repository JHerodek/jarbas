from pathlib import Path

import pytest

from jarbas.tools.desktop_open import build_desktop_open_tools
from jarbas.tools.registry import ToolError, ToolRegistry


@pytest.fixture
def pastas(tmp_path: Path) -> tuple[Path, Path]:
    permitida = tmp_path / "Documentos"
    fora = tmp_path / "fora"
    permitida.mkdir()
    fora.mkdir()
    (permitida / "relatório.docx").write_text("x", encoding="utf-8")
    (permitida / "planilha.xlsx").write_text("x", encoding="utf-8")
    (permitida / "instalador.exe").write_text("x", encoding="utf-8")
    (permitida / "script.ps1").write_text("x", encoding="utf-8")
    (permitida / "sem_extensao").write_text("x", encoding="utf-8")
    (permitida / "sub").mkdir()
    (permitida / "sub" / "ata.pdf").write_text("x", encoding="utf-8")
    (fora / "segredo.docx").write_text("x", encoding="utf-8")
    return permitida, fora


class Abridor:
    def __init__(self) -> None:
        self.abertos: list[str] = []

    def __call__(self, alvo: str) -> None:
        self.abertos.append(alvo)


def _registro(permitida: Path, abridor: Abridor) -> ToolRegistry:
    return build_desktop_open_tools(ToolRegistry(), [permitida], opener=abridor)


def test_abre_arquivo_e_pasta_permitidos(pastas: tuple[Path, Path]) -> None:
    permitida, _ = pastas
    abridor = Abridor()
    registro = _registro(permitida, abridor)

    assert registro.call("open_path", {"path": "relatório.docx"}) == "aberto: relatório.docx"
    registro.call("open_path", {"path": "sub"})
    assert abridor.abertos == [
        str((permitida / "relatório.docx").resolve()),
        str((permitida / "sub").resolve()),
    ]


def test_recusa_caminho_fora_com_dotdot_absoluto_e_link(
    pastas: tuple[Path, Path], tmp_path: Path
) -> None:
    permitida, fora = pastas
    (permitida / "atalho.docx").symlink_to(fora / "segredo.docx")
    abridor = Abridor()
    registro = _registro(permitida, abridor)

    for caminho in ("../fora/segredo.docx", str(fora / "segredo.docx"), "atalho.docx"):
        with pytest.raises(ToolError, match="fora das pastas permitidas") as erro:
            registro.call("open_path", {"path": caminho})
        assert str(tmp_path) not in str(erro.value)
    assert abridor.abertos == []


def test_recusa_executavel_script_e_sem_extensao(pastas: tuple[Path, Path]) -> None:
    permitida, _ = pastas
    abridor = Abridor()
    registro = _registro(permitida, abridor)

    for arquivo in ("instalador.exe", "script.ps1", "sem_extensao"):
        with pytest.raises(ToolError, match="não aberto pelo Jarbas"):
            registro.call("open_path", {"path": arquivo})
    assert abridor.abertos == []


def test_arquivo_inexistente_e_erro_claro(pastas: tuple[Path, Path]) -> None:
    permitida, _ = pastas
    registro = _registro(permitida, Abridor())

    with pytest.raises(ToolError, match="não encontrado"):
        registro.call("open_path", {"path": "nao_existe.docx"})


def test_find_documents_acha_por_nome_e_tipo_com_caminho_relativo(
    pastas: tuple[Path, Path], tmp_path: Path
) -> None:
    permitida, _ = pastas
    registro = _registro(permitida, Abridor())

    assert registro.call("find_documents", {"name": "relatorio", "kind": "word"}) == [
        "Documentos/relatório.docx"
    ]
    assert registro.call("find_documents", {"name": "ata", "kind": "pdf"}) == [
        "Documentos/sub/ata.pdf"
    ]
    assert registro.call("find_documents", {"name": "planilha", "kind": "excel"}) == [
        "Documentos/planilha.xlsx"
    ]
    assert registro.call("find_documents", {"name": "planilha", "kind": "word"}) == []
    for item in registro.call("find_documents", {"name": "", "kind": "any"}):
        assert not item.startswith("/")
        assert str(tmp_path) not in item


def test_find_documents_nao_acha_executavel_nem_fora_da_pasta(
    pastas: tuple[Path, Path],
) -> None:
    permitida, fora = pastas
    (permitida / "segredo.docx").symlink_to(fora / "segredo.docx")
    registro = _registro(permitida, Abridor())

    assert registro.call("find_documents", {"name": "instalador", "kind": "any"}) == []
    assert registro.call("find_documents", {"name": "segredo", "kind": "any"}) == []


def test_find_documents_recusa_tipo_desconhecido(pastas: tuple[Path, Path]) -> None:
    permitida, _ = pastas
    registro = _registro(permitida, Abridor())

    with pytest.raises(ToolError, match="tipo de documento desconhecido"):
        registro.call("find_documents", {"name": "x", "kind": "exe"})


def test_resultado_de_find_documents_abre_com_open_path(pastas: tuple[Path, Path]) -> None:
    permitida, _ = pastas
    abridor = Abridor()
    registro = _registro(permitida, abridor)

    achado = registro.call("find_documents", {"name": "ata", "kind": "pdf"})[0]
    registro.call("open_path", {"path": achado})
    assert abridor.abertos == [str((permitida / "sub" / "ata.pdf").resolve())]
