"""Ferramentas equivalentes às nativas do Claude Code, para os três motores (F9-T12).

- `find_files` (Glob), `search_text` (Grep) e `edit_file` (Edit): só nas pastas permitidas.
- `run_powershell` (Bash): só com `shell_enabled`, sempre com confirmação na tela, nunca por
  voz, na primeira pasta permitida, sem variáveis de segredo e com tempo limite.

Spec: `specs/features/native-tools/spec.md`.
"""

import os
import re
import shutil
import subprocess
from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path

from jarbas.tools.files import scoped_path
from jarbas.tools.registry import ToolError, ToolRegistry

MAX_FIND_RESULTS = 200
MAX_SEARCH_RESULTS = 100
MAX_LINE_CHARS = 300
MAX_SEARCH_FILE_BYTES = 2 * 1024 * 1024
MAX_SHOWN_EDIT_CHARS = 500
MAX_SHELL_OUTPUT_CHARS = 8000
DEFAULT_SHELL_TIMEOUT_SECONDS = 60
# Variáveis com estes pedaços no nome não chegam ao terminal.
SECRET_ENV_MARKERS = ("KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL", "ANTHROPIC", "GEMINI")
# Proteção a mais da regra 8 da constituição (a confirmação continua sendo a defesa principal).
_SYSTEM_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bHK(LM|CU|CR|U|CC)\b",
        r"registry::",
        r"\breg(\.exe)?\s",
        r"\bregedit",
        r"\bschtasks",
        r"\bbcdedit",
        r"[a-z]:\\windows\b",
        r"\$env:(windir|systemroot)\b",
        r"program files",
        r"\bformat-volume\b",
        r"\bdiskpart\b",
    )
)
SYSTEM_REFUSAL = (
    "Comando recusado: mexe no sistema do Windows (registro, tarefas, pastas do sistema)."
)
NO_SHELL = "PowerShell não encontrado neste computador."
# Força a saída em UTF-8, para acentos chegarem certos (mesmo cuidado do terminal, F5-T13).
_UTF8_PREFIX = "[Console]::OutputEncoding = [Text.Encoding]::UTF8; "

# (argumentos, pasta de trabalho, ambiente, tempo limite) → (código de saída, saída).
ShellRunner = Callable[[list[str], Path, dict[str, str], float], tuple[int, str]]


def _run_subprocess(
    argv: list[str], cwd: Path, env: dict[str, str], timeout: float
) -> tuple[int, str]:
    completed = subprocess.run(
        argv,
        cwd=cwd,
        env=env,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        shell=False,
        check=False,
    )
    return completed.returncode, completed.stdout + completed.stderr


def find_powershell() -> str | None:
    """Caminho do PowerShell do Windows (ou do PowerShell 7), se houver."""
    return shutil.which("powershell") or shutil.which("pwsh")


def clean_env(environ: Mapping[str, str]) -> dict[str, str]:
    """Ambiente sem variáveis com cara de segredo."""
    return {
        name: value
        for name, value in environ.items()
        if not any(marker in name.upper() for marker in SECRET_ENV_MARKERS)
    }


def touches_system(command: str) -> bool:
    """True se o comando cita registro, tarefas agendadas, pastas do sistema ou discos."""
    return any(pattern.search(command) for pattern in _SYSTEM_PATTERNS)


def _shown(roots: Sequence[Path], path: Path) -> str:
    """Caminho relativo à primeira pasta permitida, quando estiver dentro dela."""
    if path.is_relative_to(roots[0]):
        return path.relative_to(roots[0]).as_posix()
    return str(path)


def _search_dir(path: str, roots: Sequence[Path]) -> Path:
    folder = scoped_path(path or ".", roots)
    if not folder.is_dir():
        raise ToolError(f"não é uma pasta: {path}")
    return folder


def _matching_files(folder: Path, pattern: str, roots: Sequence[Path]) -> Iterator[Path]:
    if not pattern or ".." in Path(pattern).parts or Path(pattern).is_absolute():
        raise ToolError("padrão inválido: use algo como **/*.md, sem '..'")
    for candidate in sorted(folder.glob(pattern)):
        resolved = candidate.resolve()
        # Links simbólicos que saem das pastas permitidas ficam de fora.
        if resolved.is_file() and any(resolved.is_relative_to(root) for root in roots):
            yield resolved


def _read_text(path: Path) -> str | None:
    if path.stat().st_size > MAX_SEARCH_FILE_BYTES:
        return None
    data = path.read_bytes()
    if b"\x00" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def build_dev_tools(
    registry: ToolRegistry,
    allowed_folders: Sequence[Path],
    *,
    shell_enabled: bool = False,
    shell_timeout: float = DEFAULT_SHELL_TIMEOUT_SECONDS,
    runner: ShellRunner = _run_subprocess,
    powershell: Callable[[], str | None] = find_powershell,
    environ: Mapping[str, str] | None = None,
) -> ToolRegistry:
    """Registra busca, edição e, com `shell_enabled`, o terminal PowerShell."""
    roots = tuple(folder.resolve() for folder in allowed_folders)

    def find_files(pattern: str, path: str = "") -> list[str]:
        """Acha arquivos por padrão (ex.: **/*.md) numa pasta permitida."""
        found = [
            _shown(roots, file)
            for file in _matching_files(_search_dir(path, roots), pattern, roots)
        ]
        if len(found) > MAX_FIND_RESULTS:
            return [*found[:MAX_FIND_RESULTS], f"... e mais {len(found) - MAX_FIND_RESULTS}"]
        return found

    def search_text(
        query: str, path: str = "", file_pattern: str = "**/*", regex: bool = False
    ) -> str:
        """Procura texto (sem diferenciar maiúsculas) nos arquivos de texto de uma pasta."""
        if not query:
            raise ToolError("informe o texto a procurar")
        try:
            matcher = re.compile(query if regex else re.escape(query), re.IGNORECASE)
        except re.error as exc:
            raise ToolError(f"expressão regular inválida: {exc}") from exc
        lines: list[str] = []
        for file in _matching_files(_search_dir(path, roots), file_pattern, roots):
            text = _read_text(file)
            if text is None:
                continue
            for number, line in enumerate(text.splitlines(), start=1):
                if matcher.search(line):
                    if len(lines) == MAX_SEARCH_RESULTS:
                        lines.append("... mais resultados omitidos; refine a busca")
                        return "\n".join(lines)
                    lines.append(f"{_shown(roots, file)}:{number}: {line.strip()[:MAX_LINE_CHARS]}")
        return "\n".join(lines) if lines else "Nada encontrado."

    def _check_edit(path: str, old_text: str) -> tuple[Path, str]:
        target = scoped_path(path, roots)
        if not target.is_file():
            raise ToolError(f"arquivo não encontrado: {path}")
        if not old_text:
            raise ToolError("informe o trecho a trocar")
        content = target.read_text(encoding="utf-8")
        count = content.count(old_text)
        if count == 0:
            raise ToolError("trecho não encontrado no arquivo")
        if count > 1:
            raise ToolError(f"o trecho aparece {count} vezes; inclua mais contexto")
        return target, content

    def describe_edit(path: str, old_text: str, new_text: str) -> str:
        _check_edit(path, old_text)
        return (
            f"Arquivo: {path}\n"
            f"Sai: {old_text[:MAX_SHOWN_EDIT_CHARS]}\n"
            f"Entra: {new_text[:MAX_SHOWN_EDIT_CHARS]}"
        )

    def edit_file(path: str, old_text: str, new_text: str) -> str:
        """Troca um trecho que aparece uma única vez num arquivo de pasta permitida."""
        target, content = _check_edit(path, old_text)
        target.write_text(content.replace(old_text, new_text, 1), encoding="utf-8")
        return f"editado: {path}"

    registry.add(
        find_files,
        "Acha arquivos pelo nome numa pasta permitida. Ex.: pattern='**/*.pdf' acha os PDFs.",
        params={
            "pattern": "Padrão de nome, ex.: **/*.md para todos os .md",
            "path": "Subpasta. Opcional; vazio = pasta principal. Nunca uma extensão.",
        },
    )
    registry.add(
        search_text,
        "Procura uma palavra DENTRO dos arquivos de uma pasta permitida e devolve caminho, "
        "linha e trecho. Ex.: query='contrato', file_pattern='**/*.docx'.",
        params={
            "query": "Palavra ou frase a procurar (sem diferenciar maiúsculas)",
            "path": "Subpasta. Opcional; vazio = pasta principal. Nunca uma extensão.",
            "file_pattern": "Quais arquivos olhar, ex.: **/*.md para todos os .md. Opcional.",
            "regex": "true se query for expressão regular. Opcional; padrão false.",
        },
    )
    registry.add(
        edit_file,
        "Troca um trecho exato (que aparece uma vez) por outro num arquivo de pasta permitida. "
        "Pede confirmação na tela.",
        confirms=True,
        describe=describe_edit,
        params={
            "path": "Caminho do arquivo, ex.: notas/a.md",
            "old_text": "Trecho atual, exatamente como está no arquivo",
            "new_text": "Trecho novo que entra no lugar",
        },
    )

    if shell_enabled:

        def _check_command(command: str) -> str:
            if not command.strip():
                raise ToolError("informe o comando")
            if not roots:
                raise ToolError("nenhuma pasta permitida na configuração")
            if touches_system(command):
                raise ToolError(SYSTEM_REFUSAL)
            executable = powershell()
            if executable is None:
                raise ToolError(NO_SHELL)
            return executable

        def describe_command(command: str) -> str:
            _check_command(command)
            return f"Comando do PowerShell:\n{command}"

        def run_powershell(command: str) -> str:
            """Roda um comando do PowerShell na primeira pasta permitida."""
            executable = _check_command(command)
            argv = [executable, "-NoProfile", "-NonInteractive", "-Command", _UTF8_PREFIX + command]
            env = clean_env(os.environ if environ is None else environ)
            try:
                code, output = runner(argv, roots[0], env, shell_timeout)
            except subprocess.TimeoutExpired as exc:
                raise ToolError(f"tempo limite de {shell_timeout:g} s excedido") from exc
            if len(output) > MAX_SHELL_OUTPUT_CHARS:
                output = output[:MAX_SHELL_OUTPUT_CHARS] + "\n... saída cortada"
            return f"código {code}\n{output}"

        registry.add(
            run_powershell,
            "Roda um comando do PowerShell (Windows) na pasta permitida e devolve a saída. "
            "Pede confirmação na tela com o comando exato. Não roda por comando de voz.",
            confirms=True,
            describe=describe_command,
            voice_blocked=True,
            params={"command": "Comando do PowerShell, ex.: Get-ChildItem *.md"},
        )
    return registry
