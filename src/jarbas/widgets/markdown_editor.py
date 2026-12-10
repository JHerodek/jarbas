"""Editor Markdown do painel (specs/widgets/markdown-editor/spec.md).

Abre, edita e salva `.md` só dentro das pastas permitidas, pela mesma regra de escopo
das ferramentas de arquivo. A pré-visualização é texto escapado com um conjunto
pequeno de marcações: HTML bruto, imagens e links nunca viram elementos ativos.
"""

import html
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from jarbas.tools.files import scoped_path
from jarbas.tools.registry import ToolError
from jarbas.widgets.base import Widget

NOT_ALLOWED = "Esta pasta não está entre as que posso acessar."
NOT_MARKDOWN = "Só abro arquivos .md."
CHANGED_ON_DISK = "O arquivo mudou no disco desde que foi aberto. Confirme para sobrescrever."

_BOLD = re.compile(r"\*\*(.+?)\*\*")
_CODE = re.compile(r"`([^`]+)`")
_ITALIC = re.compile(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])|(?<!\w)_(?!\s)(.+?)(?<!\s)_(?!\w)")
_IMAGE_OR_LINK = re.compile(r"!?\[([^\]]*)\]\(([^)]*)\)")


class EditorError(ValueError):
    """Ação recusada pelo editor. A mensagem já está em pt-BR para a tela."""


def _inline(text: str) -> str:
    """Escapa tudo primeiro; só depois aplica as marcações permitidas."""
    escaped = html.escape(text, quote=False)
    # Imagens e links viram texto simples: nada é carregado nem aberto automaticamente.
    escaped = _IMAGE_OR_LINK.sub(lambda m: f"{m.group(1)} ({m.group(2)})", escaped)
    escaped = _CODE.sub(r"<code>\1</code>", escaped)
    escaped = _BOLD.sub(r"<b>\1</b>", escaped)
    escaped = _ITALIC.sub(lambda m: f"<i>{m.group(1) or m.group(2)}</i>", escaped)
    return escaped


def render_preview(markdown: str) -> str:
    """HTML de pré-visualização: títulos, listas, negrito, itálico, código e parágrafos."""
    out: list[str] = []
    in_list = False
    for raw in markdown.splitlines():
        line = raw.rstrip()
        heading = re.match(r"^(#{1,6})\s+(.*)$", line)
        bullet = re.match(r"^\s*[-*]\s+(.*)$", line)
        if bullet:
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{_inline(bullet.group(1))}</li>")
            continue
        if in_list:
            out.append("</ul>")
            in_list = False
        if heading:
            level = len(heading.group(1))
            out.append(f"<h{level}>{_inline(heading.group(2))}</h{level}>")
        elif line:
            out.append(f"<p>{_inline(line)}</p>")
    if in_list:
        out.append("</ul>")
    return "\n".join(out)


@dataclass
class _Document:
    path: Path
    loaded_mtime_ns: int


class MarkdownEditorWidget(Widget):
    widget_id = "editor-markdown"
    title = "Editor Markdown"
    width = 360
    height = 320

    def __init__(self, allowed_folders: Sequence[Path]) -> None:
        self._roots = tuple(folder.resolve() for folder in allowed_folders)
        self.text = ""
        self._document: _Document | None = None

    @property
    def path(self) -> Path | None:
        return None if self._document is None else self._document.path

    @property
    def preview(self) -> str:
        return render_preview(self.text)

    def open_file(self, raw_path: str) -> None:
        target = self._resolve(raw_path)
        if target.suffix.lower() != ".md":
            raise EditorError(NOT_MARKDOWN)
        if not target.is_file():
            raise EditorError(f"Arquivo não encontrado: {raw_path}")
        try:
            text = target.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raise EditorError(
                "O arquivo não está em UTF-8; salve-o em UTF-8 e tente de novo."
            ) from None
        except OSError:
            raise EditorError(f"Não foi possível ler o arquivo: {raw_path}") from None
        self.text = text
        self._document = _Document(target, target.stat().st_mtime_ns)

    def edit(self, text: str) -> None:
        self.text = text

    def save(self, confirm_overwrite: bool = False) -> None:
        """Grava o texto no arquivo aberto. Pede confirmação se o arquivo mudou no disco."""
        if self._document is None:
            raise EditorError("Nenhum arquivo aberto.")
        target = self._resolve(str(self._document.path))
        changed = target.exists() and target.stat().st_mtime_ns != self._document.loaded_mtime_ns
        if changed and not confirm_overwrite:
            raise EditorError(CHANGED_ON_DISK)
        try:
            target.write_text(self.text, encoding="utf-8")
        except OSError:
            raise EditorError(
                "Não foi possível gravar o arquivo (somente leitura ou em uso)."
            ) from None
        self._document.loaded_mtime_ns = target.stat().st_mtime_ns

    def _resolve(self, raw_path: str) -> Path:
        try:
            return scoped_path(raw_path, self._roots)
        except ToolError:
            raise EditorError(NOT_ALLOWED) from None
