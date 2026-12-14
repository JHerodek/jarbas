"""Conector da pasta sincronizada do OneDrive: lista e lê documentos, somente leitura.

Só lê dentro da pasta configurada (`pasta_onedrive`). Caminho com `..`, caminho absoluto
ou link que sai da pasta é recusado. Formatos: .docx, .xlsx, .pptx, .pdf, .txt e .md.
Nunca grava, apaga nem move nada.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

import openpyxl
import pdfplumber
from docx import Document as DocxDocumento
from openjarvis.connectors._stubs import BaseConnector, Document, SyncStatus
from pptx import Presentation

CONNECTOR_ID = "onedrive_folder"
EXTENSOES = frozenset({".docx", ".xlsx", ".pptx", ".pdf", ".txt", ".md"})
LIMITE_CARACTERES = 200_000
MARCA_CORTE = "\n[...texto cortado]"


class ErroArquivo(Exception):
    """Arquivo fora da pasta, de formato não aceito ou que não existe."""


@dataclass(frozen=True)
class ArquivoOneDrive:
    caminho: str
    tamanho: int
    modificado_em: datetime


class PastaOneDrive:
    """Leitura de arquivos dentro de uma pasta. Nada sai dela."""

    def __init__(self, raiz: Path) -> None:
        self.raiz = raiz

    def listar(self) -> list[ArquivoOneDrive]:
        """Arquivos aceitos dentro da pasta, em ordem, sem seguir links."""
        if not self.raiz.is_dir():
            return []
        arquivos = []
        for caminho in sorted(self.raiz.rglob("*")):
            if caminho.is_symlink() or not caminho.is_file():
                continue
            if caminho.suffix.lower() not in EXTENSOES:
                continue
            estatistica = caminho.stat()
            arquivos.append(
                ArquivoOneDrive(
                    caminho=caminho.relative_to(self.raiz).as_posix(),
                    tamanho=estatistica.st_size,
                    modificado_em=datetime.fromtimestamp(estatistica.st_mtime),
                )
            )
        return arquivos

    def resolver(self, relativo: str) -> Path:
        """Caminho real do arquivo, ou `ErroArquivo` se ele sai da pasta ou não é aceito."""
        texto = relativo.replace("\\", "/").strip()
        if not texto or PurePosixPath(texto).is_absolute() or PureWindowsPath(texto).drive:
            raise ErroArquivo("Caminho fora da pasta do OneDrive.")
        if ".." in PurePosixPath(texto).parts:
            raise ErroArquivo("Caminho fora da pasta do OneDrive.")
        try:
            raiz = self.raiz.resolve()
            candidato = (raiz / texto).resolve()
        except (ValueError, OSError) as erro:  # caractere nulo ou nome que o sistema recusa
            raise ErroArquivo("Caminho fora da pasta do OneDrive.") from erro
        if not candidato.is_relative_to(raiz):
            raise ErroArquivo("Caminho fora da pasta do OneDrive.")
        if candidato.suffix.lower() not in EXTENSOES:
            raise ErroArquivo("Formato de arquivo não aceito pelo Alfred.")
        if not candidato.is_file():
            raise ErroArquivo("Arquivo não encontrado na pasta do OneDrive.")
        return candidato

    def ler_texto(self, relativo: str) -> str:
        """Texto do arquivo, cortado em `LIMITE_CARACTERES` com aviso."""
        caminho = self.resolver(relativo)
        texto = _extrair(caminho)
        if len(texto) > LIMITE_CARACTERES:
            return texto[:LIMITE_CARACTERES] + MARCA_CORTE
        return texto


def _extrair(caminho: Path) -> str:
    extensao = caminho.suffix.lower()
    if extensao in {".txt", ".md"}:
        return caminho.read_text(encoding="utf-8", errors="replace")
    if extensao == ".docx":
        return _texto_docx(caminho)
    if extensao == ".xlsx":
        return _texto_xlsx(caminho)
    if extensao == ".pptx":
        return _texto_pptx(caminho)
    return _texto_pdf(caminho)


def _texto_docx(caminho: Path) -> str:
    documento = DocxDocumento(str(caminho))
    partes = [p.text for p in documento.paragraphs if p.text.strip()]
    for tabela in documento.tables:
        for linha in tabela.rows:
            partes.append("\t".join(celula.text for celula in linha.cells))
    return "\n".join(partes)


def _texto_xlsx(caminho: Path) -> str:
    pasta = openpyxl.load_workbook(str(caminho), read_only=True, data_only=True)
    try:
        partes: list[str] = []
        for planilha in pasta.worksheets:
            partes.append(f"[Planilha: {planilha.title}]")
            for linha in planilha.iter_rows(values_only=True):
                valores = ["" if valor is None else str(valor) for valor in linha]
                if any(valores):
                    partes.append("\t".join(valores))
        return "\n".join(partes)
    finally:
        pasta.close()


def _texto_pptx(caminho: Path) -> str:
    apresentacao = Presentation(str(caminho))
    partes: list[str] = []
    for numero, slide in enumerate(apresentacao.slides, start=1):
        partes.append(f"[Slide {numero}]")
        for forma in slide.shapes:
            if forma.has_text_frame and forma.text_frame.text.strip():
                partes.append(forma.text_frame.text)
    return "\n".join(partes)


def _texto_pdf(caminho: Path) -> str:
    with pdfplumber.open(str(caminho)) as pdf:
        return "\n".join((pagina.extract_text() or "") for pagina in pdf.pages)


# OpenJarvis não tem tipos para o pacote: a herança de Any é esperada (ver rules/code-style.md).
class OneDriveFolderConnector(BaseConnector):  # type: ignore[misc]
    """Conector que expõe os documentos da pasta do OneDrive ao Alfred."""

    connector_id = CONNECTOR_ID
    display_name = "Pasta do OneDrive"
    auth_type = "filesystem"

    def __init__(self, raiz: Path | None = None) -> None:
        self._pasta = PastaOneDrive(raiz if raiz is not None else Path())
        self._ultimo_erro: str | None = None

    @property
    def pasta(self) -> PastaOneDrive:
        return self._pasta

    def is_connected(self) -> bool:
        return self._pasta.raiz.is_dir()

    def disconnect(self) -> None:
        return None

    def sync(
        self, *, since: datetime | None = None, cursor: str | None = None
    ) -> Iterator[Document]:
        """Um documento por arquivo aceito, com texto extraído. Arquivo ilegível é pulado."""
        self._ultimo_erro = None
        for arquivo in self._pasta.listar():
            if since is not None and arquivo.modificado_em <= since:
                continue
            try:
                texto = self._pasta.ler_texto(arquivo.caminho)
            except Exception as erro:
                self._ultimo_erro = f"{arquivo.caminho}: {type(erro).__name__}"
                continue
            yield Document(
                doc_id=f"{CONNECTOR_ID}:{arquivo.caminho}",
                source=CONNECTOR_ID,
                doc_type=PurePosixPath(arquivo.caminho).suffix.lstrip(".").lower(),
                content=texto,
                title=PurePosixPath(arquivo.caminho).name,
                timestamp=arquivo.modificado_em,
                metadata={"caminho": arquivo.caminho, "tamanho": arquivo.tamanho},
            )

    def sync_status(self) -> SyncStatus:
        return SyncStatus(state="error" if self._ultimo_erro else "idle", error=self._ultimo_erro)

    def mcp_tools(self) -> list[Any]:
        return []
