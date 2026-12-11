"""Ferramentas `open_path` e `find_documents`: abrir e procurar só nas pastas permitidas.

Abrir usa o programa padrão do Windows. O abridor é injetado, para que os testes usem um
abridor simulado. Arquivo com extensão fora da lista permitida (executáveis, scripts, atalhos)
é recusado: abrir um arquivo nunca vira executar programa.

`find_documents` devolve caminhos no formato `<nome da pasta>/<caminho>`, que `open_path`
aceita de volta. Nenhum caminho absoluto sai desta ferramenta.
"""

import os
import re
import unicodedata
from collections.abc import Callable, Sequence
from pathlib import Path

from jarbas.tools.files import scoped_path
from jarbas.tools.registry import ToolError, ToolRegistry

Opener = Callable[[str], None]

# Documentos, planilhas, apresentações, PDF, texto e imagens. Fora desta lista não se abre nada.
OPENABLE_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".doc", ".docx", ".odt", ".rtf",
        ".xls", ".xlsx", ".ods", ".csv",
        ".ppt", ".pptx", ".odp",
        ".pdf", ".txt", ".md",
        ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp",
    }
)  # fmt: skip
_WORD = frozenset({".doc", ".docx", ".odt"})
_EXCEL = frozenset({".xls", ".xlsx", ".ods", ".csv"})
_POWERPOINT = frozenset({".ppt", ".pptx", ".odp"})
_PDF = frozenset({".pdf"})
DOCUMENT_KINDS: dict[str, frozenset[str]] = {
    "word": _WORD,
    "excel": _EXCEL,
    "powerpoint": _POWERPOINT,
    "pdf": _PDF,
    "any": _WORD | _EXCEL | _POWERPOINT | _PDF | frozenset({".txt", ".md"}),
}
MAX_FIND_RESULTS = 20


def shell_open(target: str) -> None:
    """Abre arquivo, pasta ou endereço com o programa padrão do Windows."""
    startfile = getattr(os, "startfile", None)
    if startfile is None:
        raise ToolError("abrir com o programa padrão só funciona no Windows")
    startfile(target)


def fold_text(text: str) -> str:
    """Minúsculas e sem acento, para comparar nomes de arquivo e apelidos."""
    decomposed = unicodedata.normalize("NFKD", text)
    without_accents = "".join(c for c in decomposed if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", without_accents).strip().casefold()


def folder_label(root: Path) -> str:
    """Nome curto de uma pasta permitida, usado nos caminhos devolvidos ao motor."""
    return root.name or "raiz"


def _resolve(raw: str, roots: Sequence[Path]) -> Path:
    """Caminho dentro de uma pasta permitida. Aceita `<nome da pasta>/<caminho>`."""
    normalized = raw.replace("\\", "/")
    for root in roots:
        prefix = folder_label(root) + "/"
        if normalized.startswith(prefix):
            return _checked(normalized[len(prefix) :], [root])
    return _checked(raw, roots)


def _checked(raw: str, roots: Sequence[Path]) -> Path:
    # Sem o caminho pedido na mensagem: o motor não deve receber caminho absoluto.
    try:
        return scoped_path(raw, roots)
    except ToolError as exc:
        raise ToolError("caminho fora das pastas permitidas") from exc


def build_desktop_open_tools(
    registry: ToolRegistry,
    allowed_folders: Sequence[Path],
    *,
    opener: Opener = shell_open,
) -> ToolRegistry:
    """Registra `open_path` e `find_documents` restritas às pastas permitidas."""
    roots = tuple(folder.resolve() for folder in allowed_folders)

    def open_path(path: str) -> str:
        """Abre um arquivo ou uma pasta permitida com o programa padrão."""
        target = _resolve(path, roots)
        if not target.exists():
            raise ToolError("arquivo ou pasta não encontrado")
        if target.is_file() and target.suffix.lower() not in OPENABLE_EXTENSIONS:
            kind = target.suffix or "sem extensão"
            raise ToolError(f"tipo de arquivo não aberto pelo Jarbas: {kind}")
        opener(str(target))
        return f"aberto: {target.name}"

    def find_documents(name: str, kind: str = "any") -> list[str]:
        """Procura documentos pelo nome nas pastas permitidas.

        kind: word, excel, powerpoint, pdf ou any.
        """
        extensions = DOCUMENT_KINDS.get(kind)
        if extensions is None:
            raise ToolError(f"tipo de documento desconhecido: {kind}")
        wanted = fold_text(name)
        results: list[str] = []
        for root in roots:
            for found in sorted(root.rglob("*")):
                if len(results) >= MAX_FIND_RESULTS:
                    return results
                if found.suffix.lower() not in extensions or not found.is_file():
                    continue
                resolved = found.resolve()
                if not resolved.is_relative_to(root):
                    continue  # link simbólico para fora da pasta permitida
                if wanted not in fold_text(found.name):
                    continue
                relative = resolved.relative_to(root).as_posix()
                results.append(f"{folder_label(root)}/{relative}")
        return results

    registry.add(
        open_path,
        "Abre um arquivo ou pasta permitida com o programa padrão.",
        params={"path": "Caminho do arquivo ou pasta, ex.: relatorios/vendas.xlsx"},
    )
    registry.add(
        find_documents,
        "Procura documentos pelo nome nas pastas permitidas; kind é word, excel, powerpoint, "
        "pdf ou any.",
        params={
            "name": "Parte do nome do documento, ex.: orçamento",
            "kind": "word, excel, powerpoint, pdf ou any. Opcional; padrão any.",
        },
    )
    return registry
