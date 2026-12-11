"""Ferramentas de arquivo com escopo: listar, ler e gravar só dentro das pastas permitidas.

Todo caminho é resolvido (`..` e links simbólicos incluídos) antes da conferência.
Caminho relativo é tomado a partir da primeira pasta permitida.
"""

from collections.abc import Sequence
from pathlib import Path

from jarbas.tools.registry import ToolError, ToolRegistry


def scoped_path(raw: str, roots: Sequence[Path]) -> Path:
    """Devolve o caminho resolvido, ou levanta `ToolError` se ficar fora das pastas permitidas."""
    if not roots:
        raise ToolError("nenhuma pasta permitida na configuração")
    candidate = Path(raw)
    if not candidate.is_absolute():
        candidate = roots[0] / candidate
    resolved = candidate.resolve()
    if not any(resolved.is_relative_to(root) for root in roots):
        raise ToolError(f"caminho fora das pastas permitidas: {raw}")
    return resolved


def build_file_tools(registry: ToolRegistry, allowed_folders: Sequence[Path]) -> ToolRegistry:
    """Registra `list_dir`, `read_file` e `write_file` restritas às pastas informadas."""
    roots = tuple(folder.resolve() for folder in allowed_folders)

    def list_dir(path: str) -> list[str]:
        """Lista os nomes de uma pasta permitida."""
        target = scoped_path(path, roots)
        if not target.is_dir():
            raise ToolError(f"não é uma pasta: {path}")
        return sorted(entry.name for entry in target.iterdir())

    def read_file(path: str) -> str:
        """Lê um arquivo de texto de uma pasta permitida."""
        target = scoped_path(path, roots)
        if not target.is_file():
            raise ToolError(f"arquivo não encontrado: {path}")
        return target.read_text(encoding="utf-8")

    def write_file(path: str, content: str) -> str:
        """Grava um arquivo de texto em uma pasta permitida, substituindo o conteúdo."""
        target = scoped_path(path, roots)
        if target.is_dir():
            raise ToolError(f"é uma pasta, não um arquivo: {path}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return f"gravado: {path}"

    registry.add(
        list_dir,
        "Lista os arquivos e pastas de uma pasta permitida.",
        params={"path": "Pasta relativa à pasta principal, ex.: notas; use . para a principal"},
    )
    registry.add(
        read_file,
        "Lê um arquivo de texto de uma pasta permitida.",
        params={"path": "Caminho do arquivo, ex.: notas/reuniao.md"},
    )
    registry.add(
        write_file,
        "Grava um arquivo de texto em uma pasta permitida.",
        params={
            "path": "Caminho do arquivo, ex.: notas/lista.md",
            "content": "Texto completo do arquivo",
        },
    )
    return registry
