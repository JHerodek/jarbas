"""Formato da boca (visema) para cada fonema da voz Piper, para a linha de voz do rosto.

A Piper informa quantas amostras de áudio cada fonema ocupa (alinhamento). Aqui cada fonema
em IPA vira um de poucos formatos de boca, e o alinhamento vira uma linha do tempo que diz qual
formato está soando em cada amostra. Só código determinístico: nada vai a motor de IA.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Protocol

REST = "rest"  # boca parada: pausa, silêncio, pontuação
OPEN = "open"  # aberta: a
WIDE = "wide"  # esticada: e, i
ROUND = "round"  # arredondada: o, u
CLOSED = "closed"  # fechada: m, b, p
TEETH = "teeth"  # lábio nos dentes: f, v
NARROW = "narrow"  # entreaberta: as outras consoantes

VISEMES = (REST, OPEN, WIDE, ROUND, CLOSED, TEETH, NARROW)

_BY_PHONEME: dict[str, str] = {}
for _chars, _viseme in (
    ("aɐæɑʌ", OPEN),
    ("eɛiɪjəɨ", WIDE),
    ("oɔuʊwɵy", ROUND),
    ("mbp", CLOSED),
    ("fv", TEETH),
    (" .,;:!?¡¿—…^$_", REST),
):
    for _char in _chars:
        _BY_PHONEME[_char] = _viseme

# Marcas que não mudam a boca: acento tônico, alongamento e diacríticos (til, etc.).
_MODIFIERS = frozenset("ˈˌːˑ̩̪̞̝̃͡")


def viseme_for(phoneme: str) -> str | None:
    """Formato de boca de um fonema; `None` para marcas que só modificam o fonema anterior."""
    if not phoneme or all(char in _MODIFIERS for char in phoneme):
        return None
    return _BY_PHONEME.get(phoneme[0], NARROW)


class Alignment(Protocol):
    """Fonema e quantas amostras de áudio ele ocupa (como o `PhonemeAlignment` da Piper)."""

    @property
    def phoneme(self) -> str: ...

    @property
    def num_samples(self) -> int: ...


@dataclass(frozen=True)
class VisemeSpan:
    """Formato de boca que soa até a amostra `end` (exclusiva) do trecho de áudio."""

    end: int
    viseme: str


def timeline(alignments: Iterable[Alignment]) -> list[VisemeSpan]:
    """Linha do tempo de visemas de um trecho de áudio; marcas herdam o formato anterior."""
    spans: list[VisemeSpan] = []
    position = 0
    current = REST
    for item in alignments:
        position += max(0, int(item.num_samples))
        found = viseme_for(item.phoneme)
        if found is not None:
            current = found
        if spans and spans[-1].viseme == current:
            spans[-1] = VisemeSpan(position, current)
        else:
            spans.append(VisemeSpan(position, current))
    return spans


def viseme_at(spans: list[VisemeSpan], sample: int) -> str:
    """Formato de boca soando na amostra `sample`; depois do fim, boca parada."""
    for span in spans:
        if sample < span.end:
            return span.viseme
    return REST
