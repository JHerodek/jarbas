"""Argumentos do Chromium dos testes: sem sandbox no contêiner (roda como root).

Não bloqueie a resolução de nomes (`--host-resolver-rules`): os testes de "sessão expirada"
simulam um redirecionamento para a tela de login, o Chromium segue esse redirecionamento pela
pilha de rede e, sem DNS, a navegação falha com `ERR_NAME_NOT_RESOLVED` (quebrou o CI Linux,
que não tem proxy). As páginas continuam interceptadas pelo Playwright.
"""

from __future__ import annotations


def argumentos(executavel: str | None) -> tuple[str, ...]:
    """`--no-sandbox` só quando há executável do contêiner (roda como root)."""
    return ("--no-sandbox",) if executavel else ()
