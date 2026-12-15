"""Node.js que acompanha o instalador do Alfred.

A ponte do WhatsApp roda em Node e o canal do OpenJarvis a procura no PATH. O instalador
traz o Node em `<instalação>\\node`, mas essa pasta não está no PATH do usuário: sem este
ajuste o canal só registra um erro em log e o WhatsApp nunca conecta.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def pasta_do_node_embutido(executavel_python: Path | None = None) -> Path | None:
    """A pasta `node` ao lado do ambiente virtual (`<raiz>/.venv/Scripts/python.exe`)."""
    executavel = Path(sys.executable) if executavel_python is None else executavel_python
    for pai in list(executavel.parents)[:4]:
        candidata = pai / "node"
        if (candidata / "node.exe").exists() or (candidata / "bin" / "node").exists():
            return candidata
    return None


def garantir_node_no_path(
    ambiente: dict[str, str] | None = None, executavel_python: Path | None = None
) -> Path | None:
    """Põe o Node embutido na frente do PATH, se existir. Devolve a pasta usada."""
    alvo = os.environ if ambiente is None else ambiente
    pasta = pasta_do_node_embutido(executavel_python)
    if pasta is None:
        return None
    chave = next((k for k in alvo if k.upper() == "PATH"), "PATH")
    atual = alvo.get(chave, "")
    if str(pasta) not in atual.split(os.pathsep):
        alvo[chave] = f"{pasta}{os.pathsep}{atual}" if atual else str(pasta)
    return pasta
