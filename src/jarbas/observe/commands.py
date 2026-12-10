"""Frases de texto e de voz que ligam ou desligam a observação.

Lista fechada, como a tabela de comandos de voz: frase fora daqui não liga nada e segue para o
motor como conversa comum. Nenhuma frase vira shell; o resultado é só uma ação da sessão.
"""

import re
from enum import Enum


class ObserveCommand(Enum):
    START = "start"
    STOP = "stop"


_START = re.compile(
    r"(observe|observa)( a| o)? (minha semana|meu computador|meu pc|meu uso)"
    r"|come[çc]a (a )?observar"
    r"|(liga|ligue|inicie|iniciar) a observa[çc][ãa]o",
    re.IGNORECASE,
)
_STOP = re.compile(
    r"(para|pare|parar|desliga|desligue|desligar) (de )?observar"
    r"|(para|pare|parar|desliga|desligue|desligar) a observa[çc][ãa]o",
    re.IGNORECASE,
)
_PREFIX = re.compile(r"^jarbas[,]?\s+", re.IGNORECASE)


def parse_observe_command(text: str) -> ObserveCommand | None:
    """Frase inteira que liga ou desliga a observação, ou None para qualquer outra coisa."""
    cleaned = _PREFIX.sub("", text.strip()).rstrip(" .!?")
    if not cleaned:
        return None
    if _START.fullmatch(cleaned):
        return ObserveCommand.START
    if _STOP.fullmatch(cleaned):
        return ObserveCommand.STOP
    return None
