"""Ambiente dos processos filhos: o do Alfred, sem as variáveis que guardam segredos.

O Alfred lê chaves de API de variáveis de ambiente (`GEMINI_API_KEY`, `OPENAI_API_KEY`...).
Os programas que ele dispara (Piper, a sonda da voz do Windows, o Foundry CLI, comandos do
sistema) não precisam delas, e um filho herda tudo por padrão. Aqui elas ficam de fora
(rules/security.md, regra 4: segredos nunca vão para log nem para fora do que os usa).
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping

# Nome que indica segredo. Pega `GEMINI_API_KEY`, `GITHUB_TOKEN`, `DB_PASSWORD`, `CLIENT_SECRET`.
_NOME_SECRETO = re.compile(r"(API_?KEY|SECRET|TOKEN|PASSWORD|PASSWD|CREDENTIAL|PRIVATE_?KEY)", re.I)
# Chaves de provedores que não seguem o padrão acima.
_NOMES_EXTRAS = frozenset(
    {"GOOGLE_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"}
)


def e_segredo(nome: str) -> bool:
    return nome.upper() in _NOMES_EXTRAS or _NOME_SECRETO.search(nome) is not None


def ambiente_sem_segredos(base: Mapping[str, str] | None = None) -> dict[str, str]:
    """Cópia de `base` (padrão: `os.environ`) sem as variáveis com cara de segredo."""
    origem = os.environ if base is None else base
    return {nome: valor for nome, valor in origem.items() if not e_segredo(nome)}
