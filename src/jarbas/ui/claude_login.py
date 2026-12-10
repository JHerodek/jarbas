"""Abre o login do Claude Code numa janela própria.

A senha é digitada no Claude Code, nunca no Jarbas.

O comando é fixo (`claude /login`): nada digitado pelo usuário chega ao processo.
"""

import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence

WINDOW_TITLE = "Login do Claude"
NOT_INSTALLED_MESSAGE = "Claude Code não encontrado. Instale-o e tente de novo."
OPENED_MESSAGE = "Janela de login aberta. Entre com sua conta e volte ao Jarbas."
MANUAL_MESSAGE = "Neste sistema, rode 'claude /login' no terminal."

Launcher = Callable[[Sequence[str]], object]


def open_claude_login(
    which: Callable[[str], str | None] = shutil.which,
    launch: Launcher = subprocess.Popen,
    platform: str = sys.platform,
) -> str:
    """Abre a janela de login e devolve a mensagem para a tela."""
    if which("claude") is None:
        return NOT_INSTALLED_MESSAGE
    if platform != "win32":
        return MANUAL_MESSAGE
    # `start` é comando do cmd: abre uma janela nova que fica aberta após o login.
    launch(["cmd", "/c", "start", WINDOW_TITLE, "cmd", "/k", "claude /login"])
    return OPENED_MESSAGE
