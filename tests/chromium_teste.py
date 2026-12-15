"""Argumentos do Chromium dos testes: sem sandbox no contêiner e sem resolver nome nenhum.

As páginas dos testes são interceptadas pelo Playwright, mas o Chromium ainda abre conexões
antecipadas para o host da página. `MAP * ~NOTFOUND` faz todo nome falhar no DNS, então nada
sai da máquina, nem mesmo o início de uma conexão TLS.
"""

from __future__ import annotations

ARGUMENTOS_SEM_REDE = (
    "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1",
)


def argumentos(executavel: str | None) -> tuple[str, ...]:
    """`--no-sandbox` só quando há executável do contêiner (roda como root)."""
    return (("--no-sandbox",) if executavel else ()) + ARGUMENTOS_SEM_REDE
