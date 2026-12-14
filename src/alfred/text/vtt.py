"""Leitor de transcrições WebVTT (.vtt) do Teams, por código, sem dependências extras."""

from __future__ import annotations

import re
from dataclasses import dataclass

_TEMPO = re.compile(r"^(\d{1,2}:)?\d{2}:\d{2}[.,]\d{3}\s+-->\s+(\d{1,2}:)?\d{2}:\d{2}[.,]\d{3}")
_VOZ = re.compile(r"<v(?:\.[^\s>]+)?\s+([^>]+)>")
_TAGS = re.compile(r"</?[^>]+>")


class ErroVtt(ValueError):
    """O conteúdo não é uma transcrição WebVTT válida."""


@dataclass(frozen=True)
class Segmento:
    inicio: str
    fim: str
    orador: str | None
    texto: str


def parse_vtt(conteudo: str) -> list[Segmento]:
    """Extrai os blocos de fala. Aceita `<v Nome>` e texto em mais de uma linha."""
    linhas = conteudo.replace("﻿", "").splitlines()
    if not linhas or not linhas[0].strip().startswith("WEBVTT"):
        raise ErroVtt("O arquivo não começa com o cabeçalho WEBVTT.")

    segmentos: list[Segmento] = []
    i = 1
    while i < len(linhas):
        casa = _TEMPO.match(linhas[i].strip())
        if not casa:
            i += 1
            continue
        inicio, fim = [p.strip() for p in linhas[i].split("-->")]
        i += 1
        falas: list[str] = []
        while i < len(linhas) and linhas[i].strip():
            falas.append(linhas[i].strip())
            i += 1
        orador, texto = _separar_orador(" ".join(falas))
        if texto:
            segmentos.append(Segmento(inicio=inicio, fim=fim, orador=orador, texto=texto))
    return segmentos


def _separar_orador(bloco: str) -> tuple[str | None, str]:
    voz = _VOZ.search(bloco)
    orador = voz.group(1).strip() if voz else None
    return orador, " ".join(_TAGS.sub("", bloco).split())


def texto_da_transcricao(segmentos: list[Segmento]) -> str:
    """Uma linha por fala: `Orador: texto` (ou só o texto, sem orador identificado)."""
    return "\n".join(f"{s.orador}: {s.texto}" if s.orador else s.texto for s in segmentos)
