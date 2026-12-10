#!/usr/bin/env python3
"""PreToolUse hook: blocks dangerous shell commands before Claude Code runs them.

IMPORTANT: matching command text against patterns is a safety net, not a
security boundary. Commands can be rewritten in ways no pattern catches.
The real barriers are the `deny` rules in .claude/settings.json and
credentials with minimal scope.

Input: hook JSON on stdin (tool_input.command).
Block: exit code 2 with the reason on stderr (Claude receives the reason).
Allow: exit code 0 with no output (normal permission flow continues).
Uses only the Python standard library.
"""

from __future__ import annotations

import json
import re
import sys

WINDOWS_DIR = r"(?i)(c:[\\/]+windows\b|/c/windows\b|%windir%|\$env:windir|%systemroot%)"

BLOCKED: list[tuple[str, str]] = [
    # Git: no force push, no push to main, no PR merge.
    (r"\bgit\s+push\b.*(\s--force(-with-lease)?\b|\s-f\b|\s\+\S+)",
     "force push é proibido neste projeto."),
    (r"\bgit\s+push\b.*(\smain\b|:main\b|\smaster\b|:master\b)",
     "push direto na branch principal é proibido; use a branch da tarefa e abra um PR."),
    (r"\bgh\s+pr\s+merge\b",
     "merge de PR é feito só pelo usuário."),
    (r"\bgh\s+api\b.*/merge\b",
     "merge de PR é feito só pelo usuário."),
    # Windows system: registry, scheduled tasks, system folders.
    (r"\breg(\.exe)?\s+(add|delete|import|load|unload|restore|copy)\b",
     "alterar o registro do Windows é proibido."),
    (r"(?i)\b(Set|New|Remove|Rename)-ItemProperty\b.*\bHK(LM|CU|CR|U|CC)\b",
     "alterar o registro do Windows é proibido."),
    (r"(?i)\bschtasks(\.exe)?\b",
     "agendamentos do Windows não são criados pelo Claude; use o agendador interno do Jarbas."),
    (r"(?i)\b(Register|Unregister|Set)-ScheduledTask\b",
     "agendamentos do Windows não são criados pelo Claude; use o agendador interno do Jarbas."),
    (WINDOWS_DIR,
     "comandos sobre a pasta do Windows são proibidos (só leitura com dir/ls/type/cat é permitida)."),
    # Real user data: never touch the SQLite database in AppData directly.
    (r"(?i)\bsqlite3\b.*appdata",
     "o banco real do Jarbas não é alterado por comando avulso; gere uma migração no PR."),
]

READ_ONLY_WINDOWS = re.compile(r"(?i)^\s*(dir|ls|type|cat|Get-ChildItem|Get-Content)\b")


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0  # Unreadable input: do not block; deny rules still apply.

    command = str((payload.get("tool_input") or {}).get("command") or "")
    if not command:
        return 0

    for pattern, reason in BLOCKED:
        if re.search(pattern, command):
            if pattern == WINDOWS_DIR and READ_ONLY_WINDOWS.match(command) and not re.search(r"[>|;&]", command):
                continue
            print(f"Bloqueado pelo hook validate_bash.py: {reason}", file=sys.stderr)
            print(f"Comando: {command}", file=sys.stderr)
            print("Se for realmente necessário, peça ao usuário para rodar o comando ele mesmo.", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
