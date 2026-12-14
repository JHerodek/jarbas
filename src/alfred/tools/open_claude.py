"""Atalho "abrir Claude": abre https://claude.ai no navegador padrão. Só isso.

Não envia nada, não lê nada e não guarda nada. É uma ação local de leitura: abre a página.
"""

from __future__ import annotations

import webbrowser
from collections.abc import Callable, Mapping
from typing import Any

from alfred.tools.registry import Ferramenta, TipoFerramenta

NOME_FERRAMENTA = "abrir_claude"
URL_CLAUDE = "https://claude.ai"
MENSAGEM_ABERTA = "Abri o Claude no navegador."
MENSAGEM_FALHA = "Não consegui abrir o navegador. Abra este endereço: https://claude.ai"


def abrir_claude(abrir: Callable[[str], bool] | None = None) -> str:
    """Abre o Claude. Devolve a mensagem em pt-BR para a interface."""
    try:
        aberto = (abrir or webbrowser.open)(URL_CLAUDE)
    except Exception:
        return MENSAGEM_FALHA
    return MENSAGEM_ABERTA if aberto else MENSAGEM_FALHA


def criar_ferramenta_abrir_claude(abrir: Callable[[str], bool] | None = None) -> Ferramenta:
    """Ferramenta de leitura, sem argumentos."""

    def executor(argumentos: Mapping[str, Any]) -> str:
        return abrir_claude(abrir)

    return Ferramenta(
        nome=NOME_FERRAMENTA,
        tipo=TipoFerramenta.LEITURA,
        descricao="Abre o Claude (claude.ai) no navegador padrão.",
        executor=executor,
        descrever=lambda argumentos: "Abrir https://claude.ai no navegador.",
    )
