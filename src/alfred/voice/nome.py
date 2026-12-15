"""Detector provisório da palavra de ativação "Alfred" (FU-T27).

Recebe o texto já transcrito pelo Whisper local e diz se o usuário chamou o Alfred. Fica atrás da
interface `DetectorDeNome` para ser trocado por um detector dedicado (openWakeWord) depois.
O texto de quem não chamou o Alfred é descartado: nunca sai daqui nem vai ao log.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Protocol

# Palavras que podem vir antes do nome ("ei Alfred", "oi, Alfred").
_CHAMADAS = frozenset({"ei", "e", "oi", "ola", "hey", "hei", "fala"})
# "Alfredo" é como o Whisper costuma escrever o nome em pt-BR.
_NOMES = frozenset({"alfred", "alfredo"})
_MAX_PALAVRAS_ANTES = 1
_PALAVRA = re.compile(r"\w+", re.UNICODE)


class DetectorDeNome(Protocol):
    def procurar(self, texto: str) -> str | None:
        """None: o Alfred não foi chamado. Texto (talvez vazio): o que veio depois do nome."""
        ...


def _sem_acento(texto: str) -> str:
    base = unicodedata.normalize("NFD", texto)
    return "".join(c for c in base if unicodedata.category(c) != "Mn").lower()


class DetectorPorTexto:
    """Procura o nome no começo da frase transcrita."""

    def procurar(self, texto: str) -> str | None:
        palavras = list(_PALAVRA.finditer(texto))
        for posicao, achado in enumerate(palavras[: _MAX_PALAVRAS_ANTES + 1]):
            if _sem_acento(achado.group()) in _NOMES:
                antes = [_sem_acento(p.group()) for p in palavras[:posicao]]
                if all(p in _CHAMADAS for p in antes):
                    return texto[achado.end() :].lstrip(" ,.;:!?-—").strip()
        return None
