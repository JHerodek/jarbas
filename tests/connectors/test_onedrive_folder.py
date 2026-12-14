"""Testes do conector da pasta do OneDrive: leitura por formato e recusa fora da pasta.

Usa arquivos sintéticos: .txt e .md em `tests/fixtures/docs/`; .docx, .xlsx, .pptx e .pdf
são gerados aqui, no tmp_path, a partir de texto de exemplo.
"""

import os
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

import openpyxl
import pytest
from docx import Document
from pptx import Presentation

from alfred.connectors.onedrive_folder import (
    LIMITE_CARACTERES,
    MARCA_CORTE,
    ErroArquivo,
    OneDriveFolderConnector,
    PastaOneDrive,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "docs"


def _pdf_sintetico(texto: str) -> bytes:
    """PDF mínimo e válido com uma linha de texto, para testar a leitura."""
    fluxo = f"BT /F1 12 Tf 72 720 Td ({texto}) Tj ET".encode("latin-1")
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 5 0 R /Resources << /Font << /F1 4 0 R >> >> >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(fluxo)).encode() + b" >>\nstream\n" + fluxo + b"\nendstream",
    ]
    corpo = b"%PDF-1.4\n"
    deslocamentos = []
    for numero, objeto in enumerate(objetos, start=1):
        deslocamentos.append(len(corpo))
        corpo += f"{numero} 0 obj\n".encode() + objeto + b"\nendobj\n"
    inicio_xref = len(corpo)
    xref = f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode()
    xref += b"".join(f"{d:010d} 00000 n \n".encode() for d in deslocamentos)
    trailer = (
        f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\nstartxref\n{inicio_xref}\n%%EOF\n"
    )
    return corpo + xref + trailer.encode()


@pytest.fixture
def pasta(tmp_path: Path) -> Path:
    raiz = tmp_path / "OneDrive"
    raiz.mkdir()
    shutil.copy(FIXTURES / "ata.txt", raiz / "ata.txt")
    shutil.copy(FIXTURES / "notas.md", raiz / "notas.md")

    documento = Document()
    documento.add_paragraph("Contrato sintético de prestação.")
    tabela = documento.add_table(rows=1, cols=2)
    tabela.rows[0].cells[0].text = "Prazo"
    tabela.rows[0].cells[1].text = "30 dias"
    documento.save(raiz / "contrato.docx")

    planilha = openpyxl.Workbook()
    aba = planilha.active
    assert aba is not None
    aba.title = "Metas"
    aba.append(["Mês", "Valor"])
    aba.append(["Janeiro", 120])
    planilha.save(raiz / "metas.xlsx")

    apresentacao = Presentation()
    slide = apresentacao.slides.add_slide(apresentacao.slide_layouts[5])
    slide.shapes.title.text = "Roteiro sintético"
    apresentacao.save(raiz / "roteiro.pptx")

    (raiz / "relatorio.pdf").write_bytes(_pdf_sintetico("Relatorio sintetico"))
    (raiz / "imagem.png").write_bytes(b"\x89PNG sintetico")
    return raiz


def test_lista_so_os_formatos_aceitos(pasta: Path) -> None:
    nomes = [arquivo.caminho for arquivo in PastaOneDrive(pasta).listar()]

    assert nomes == [
        "ata.txt",
        "contrato.docx",
        "metas.xlsx",
        "notas.md",
        "relatorio.pdf",
        "roteiro.pptx",
    ]


def test_le_txt_e_md(pasta: Path) -> None:
    pastaonedrive = PastaOneDrive(pasta)

    assert "Decisão: revisar o orçamento." in pastaonedrive.ler_texto("ata.txt")
    assert "Item dois" in pastaonedrive.ler_texto("notas.md")


def test_le_docx_com_paragrafos_e_tabelas(pasta: Path) -> None:
    texto = PastaOneDrive(pasta).ler_texto("contrato.docx")

    assert "Contrato sintético de prestação." in texto
    assert "Prazo\t30 dias" in texto


def test_le_xlsx_com_nome_da_aba_e_valores(pasta: Path) -> None:
    texto = PastaOneDrive(pasta).ler_texto("metas.xlsx")

    assert "[Planilha: Metas]" in texto
    assert "Janeiro\t120" in texto


def test_le_pptx_com_texto_do_slide(pasta: Path) -> None:
    texto = PastaOneDrive(pasta).ler_texto("roteiro.pptx")

    assert "[Slide 1]" in texto
    assert "Roteiro sintético" in texto


def test_le_pdf_com_texto_da_pagina(pasta: Path) -> None:
    assert "Relatorio sintetico" in PastaOneDrive(pasta).ler_texto("relatorio.pdf")


@pytest.mark.parametrize(
    "relativo",
    [
        "../segredo.txt",
        "pasta/../../segredo.txt",
        "/etc/passwd",
        "C:\\Windows\\win.ini",
        "..\\segredo.txt",
        "",
    ],
)
def test_recusa_caminho_fora_da_pasta(pasta: Path, relativo: str) -> None:
    (pasta.parent / "segredo.txt").write_text("fora", encoding="utf-8")

    with pytest.raises(ErroArquivo):
        PastaOneDrive(pasta).ler_texto(relativo)


def test_recusa_link_que_aponta_para_fora(pasta: Path, tmp_path: Path) -> None:
    fora = tmp_path / "fora.txt"
    fora.write_text("fora da pasta", encoding="utf-8")
    link = pasta / "atalho.txt"
    try:
        os.symlink(fora, link)
    except (OSError, NotImplementedError):
        pytest.skip("sistema sem suporte a links simbólicos")

    with pytest.raises(ErroArquivo):
        PastaOneDrive(pasta).ler_texto("atalho.txt")
    assert "atalho.txt" not in [a.caminho for a in PastaOneDrive(pasta).listar()]


def test_recusa_formato_nao_aceito_e_arquivo_inexistente(pasta: Path) -> None:
    with pytest.raises(ErroArquivo, match="Formato"):
        PastaOneDrive(pasta).ler_texto("imagem.png")
    with pytest.raises(ErroArquivo, match="não encontrado"):
        PastaOneDrive(pasta).ler_texto("nao-existe.txt")


def test_texto_longo_e_cortado_com_aviso(pasta: Path) -> None:
    (pasta / "longo.txt").write_text("a" * (LIMITE_CARACTERES + 50), encoding="utf-8")

    texto = PastaOneDrive(pasta).ler_texto("longo.txt")

    assert texto.endswith(MARCA_CORTE)
    assert len(texto) == LIMITE_CARACTERES + len(MARCA_CORTE)


def test_pasta_inexistente_nao_conecta_e_nao_lista(tmp_path: Path) -> None:
    conector = OneDriveFolderConnector(tmp_path / "nao-existe")

    assert conector.is_connected() is False
    assert PastaOneDrive(tmp_path / "nao-existe").listar() == []


def test_sync_gera_um_documento_por_arquivo_e_pula_o_ilegivel(pasta: Path) -> None:
    (pasta / "quebrado.docx").write_bytes(b"nao e um zip")
    conector = OneDriveFolderConnector(pasta)

    documentos = list(conector.sync())

    ids = {doc.doc_id for doc in documentos}
    assert "onedrive_folder:ata.txt" in ids
    assert "onedrive_folder:quebrado.docx" not in ids
    assert conector.sync_status().state == "error"
    assert "quebrado.docx" in (conector.sync_status().error or "")
    ata = next(doc for doc in documentos if doc.doc_id == "onedrive_folder:ata.txt")
    assert ata.doc_type == "txt"
    assert ata.source == "onedrive_folder"


def test_sync_respeita_o_since(pasta: Path) -> None:
    conector = OneDriveFolderConnector(pasta)

    documentos = list(conector.sync(since=datetime(2100, 1, 1)))

    assert documentos == []


def test_conector_nunca_grava_na_pasta(pasta: Path) -> None:
    antes = sorted(p.name for p in pasta.iterdir())
    list(OneDriveFolderConnector(pasta).sync())
    assert sorted(p.name for p in pasta.iterdir()) == antes
    assert zipfile.is_zipfile(pasta / "contrato.docx")


def test_resolver_recusa_caractere_nulo(pasta: Path) -> None:
    with pytest.raises(ErroArquivo):
        PastaOneDrive(pasta).resolver("a\x00.docx")
