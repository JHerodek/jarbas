"""Abrir pastas e documentos do computador, só dentro das pastas permitidas (F8-T03).

Caminho passa pelo mesmo `scoped_path` das ferramentas de arquivo. Abrir um arquivo nunca
vira executar programa: só entram extensões de documento, imagem, PDF e texto; executáveis,
scripts e atalhos são recusados pela lista, não por uma lista de proibidos.
"""

import os
from collections.abc import Callable, Sequence
from pathlib import Path

from jarbas.tools.files import scoped_path
from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.text import fold

Opener = Callable[[Path], None]

WORD_EXTENSIONS = frozenset({".doc", ".docx", ".odt", ".rtf"})
EXCEL_EXTENSIONS = frozenset({".xls", ".xlsx", ".ods", ".csv"})
POWERPOINT_EXTENSIONS = frozenset({".ppt", ".pptx", ".odp"})
PDF_EXTENSIONS = frozenset({".pdf"})
TEXT_EXTENSIONS = frozenset({".txt", ".md"})
IMAGE_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"})
OPENABLE_EXTENSIONS = (
    WORD_EXTENSIONS
    | EXCEL_EXTENSIONS
    | POWERPOINT_EXTENSIONS
    | PDF_EXTENSIONS
    | TEXT_EXTENSIONS
    | IMAGE_EXTENSIONS
)
KIND_EXTENSIONS: dict[str, frozenset[str]] = {
    "word": WORD_EXTENSIONS,
    "excel": EXCEL_EXTENSIONS,
    "powerpoint": POWERPOINT_EXTENSIONS,
    "pdf": PDF_EXTENSIONS,
    "any": OPENABLE_EXTENSIONS,
}
# Limite de resultados numa busca: o motor recebe nomes, não a pasta inteira.
MAX_FOUND = 20


def _default_open(path: Path) -> None:
    """Abre com o programa padrão do Windows. Fora do Windows, a ação não existe."""
    startfile = getattr(os, "startfile", None)
    if startfile is None:
        raise ToolError("abrir arquivos só funciona no Windows")
    startfile(str(path))


def build_desktop_open_tools(
    registry: ToolRegistry,
    allowed_folders: Sequence[Path],
    opener: Opener = _default_open,
) -> ToolRegistry:
    """Registra `open_path` e `find_documents`, restritas às pastas informadas."""
    roots = tuple(folder.resolve() for folder in allowed_folders)

    def open_path(path: str) -> str:
        """Abre uma pasta ou um arquivo permitido de uma pasta permitida."""
        target = scoped_path(path, roots)
        if not target.exists():
            raise ToolError(f"não encontrado: {path}")
        if target.is_file() and target.suffix.lower() not in OPENABLE_EXTENSIONS:
            raise ToolError(f"tipo de arquivo que o Jarbas não abre: {target.name}")
        opener(target)
        return f"Abri {'a pasta' if target.is_dir() else 'o arquivo'} {target.name}."

    def find_documents(name: str, kind: str) -> list[str]:
        """Procura arquivos pelo nome (parte dele) e tipo: word, excel, powerpoint, pdf ou any."""
        extensions = KIND_EXTENSIONS.get(kind)
        if extensions is None:
            raise ToolError(f"tipo desconhecido: {kind}; use word, excel, powerpoint, pdf ou any")
        needle = fold(name.strip())
        if not needle:
            raise ToolError("diga parte do nome do arquivo")

        found: list[str] = []
        for root in roots:
            for candidate in sorted(root.rglob("*")):
                if len(found) >= MAX_FOUND:
                    return found
                if candidate.suffix.lower() not in extensions or not candidate.is_file():
                    continue
                if needle not in fold(candidate.name):
                    continue
                if not candidate.resolve().is_relative_to(root):
                    continue  # link simbólico que sai da pasta permitida
                found.append(f"{root.name}/{candidate.relative_to(root).as_posix()}")
        return found

    registry.add(open_path, "Abre uma pasta ou um documento de uma pasta permitida.")
    registry.add(
        find_documents,
        "Procura arquivos pelo nome e tipo (word, excel, powerpoint, pdf ou any) nas pastas "
        "permitidas. Devolve caminhos relativos.",
    )
    return registry
