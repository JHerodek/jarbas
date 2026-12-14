"""Voz do Windows (SAPI) pela API COM, com `comtypes` (F7-T07).

Só funciona no Windows. Fora dele, `disponivel()` dá False e `vozes()` vem vazia, e a rota de fala
responde 503. Nada aqui passa por shell: o texto entra como argumento de `SpVoice.Speak`.
`comtypes` é importado dentro das funções, para o módulo carregar em qualquer sistema.
Teste manual no Windows: ver o passo manual do PR da F7-T07.
"""

from __future__ import annotations

import sys
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

LCID_PT_BR = "416"  # 0x0416: português do Brasil
SSFM_CRIAR_PARA_ESCRITA = 3  # SpeechStreamFileMode.SSFMCreateForWrite
SVSF_NAO_E_XML = 16  # SpeechVoiceSpeakFlags.SVSFIsNotXML: o texto não é lido como marcação SAPI
TAXA_MINIMA = -10  # limites de `SpVoice.Rate` na SAPI
TAXA_MAXIMA = 10


@contextmanager
def _com() -> Iterator[Any]:
    """Inicializa COM na thread atual (a threadpool do Starlette) e libera ao sair."""
    import comtypes  # só existe no Windows
    import comtypes.client

    # Atribuído a Any: o stub do comtypes não é tipado e o mypy acusaria a chamada.
    co_initialize: Any = comtypes.CoInitialize
    co_uninitialize: Any = comtypes.CoUninitialize
    co_initialize()
    try:
        yield comtypes.client
    finally:
        co_uninitialize()


def _vozes_pt_br(spvoice: Any) -> list[Any]:
    tokens = []
    for token in spvoice.GetVoices():
        idiomas = str(token.GetAttribute("Language")).split(";")
        if LCID_PT_BR in idiomas:
            tokens.append(token)
    return tokens


def _taxa(velocidade: float) -> int:
    """Converte a velocidade do Alfred (1.0 é normal) para a escala da SAPI (0 é normal)."""
    return max(TAXA_MINIMA, min(TAXA_MAXIMA, round((velocidade - 1.0) * 10)))


class SapiWindows:
    """Implementa `MotorSapi` (ver `voice/tts.py`) com o SpVoice do Windows."""

    def disponivel(self) -> bool:
        if sys.platform != "win32":
            return False
        try:
            return bool(self.vozes())
        except Exception:
            return False

    def vozes(self) -> Sequence[str]:
        if sys.platform != "win32":
            return []
        with _com() as client:
            spvoice = client.CreateObject("SAPI.SpVoice")
            return [str(token.GetDescription()) for token in _vozes_pt_br(spvoice)]

    def falar_para_wav(self, texto: str, destino: Path, *, voz: str, velocidade: float) -> None:
        with _com() as client:
            spvoice = client.CreateObject("SAPI.SpVoice")
            for token in _vozes_pt_br(spvoice):
                if str(token.GetDescription()) == voz:
                    spvoice.Voice = token
                    break
            spvoice.Rate = _taxa(velocidade)
            stream = client.CreateObject("SAPI.SpFileStream")
            stream.Open(str(destino), SSFM_CRIAR_PARA_ESCRITA)
            try:
                spvoice.AudioOutputStream = stream
                spvoice.Speak(texto, SVSF_NAO_E_XML)
            finally:
                stream.Close()
                spvoice.AudioOutputStream = None
