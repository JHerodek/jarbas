"""Voz do Windows (SAPI) pela API COM, com `comtypes` (F7-T07).

Só funciona no Windows. Fora dele, `disponivel()` dá False e `vozes()` vem vazia, e a rota de fala
responde 503. Nada aqui passa por shell: o texto entra como argumento de `SpVoice.Speak`.
`comtypes` é importado dentro das funções, para o módulo carregar em qualquer sistema.
Teste manual no Windows: ver o passo manual do PR da F7-T07.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from alfred.ambiente import ambiente_sem_segredos

LCID_PT_BR = "416"  # 0x0416: português do Brasil
SSFM_CRIAR_PARA_ESCRITA = 3  # SpeechStreamFileMode.SSFMCreateForWrite
SVSF_NAO_E_XML = 16  # SpeechVoiceSpeakFlags.SVSFIsNotXML: o texto não é lido como marcação SAPI
TAXA_MINIMA = -10  # limites de `SpVoice.Rate` na SAPI
TAXA_MAXIMA = 10
TEMPO_SONDA_SEGUNDOS = 30.0
# Roda num processo à parte: uma violação de acesso dentro do COM mata só a sonda, não o servidor.
CODIGO_SONDA = (
    "import sys; from alfred.voice.sapi_windows import SapiWindows; "
    "sys.exit(0 if SapiWindows().vozes() else 1)"
)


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


def _sondar_em_processo_a_parte() -> bool:
    """Código de saída 0 = há voz pt-BR. Queda, tempo esgotado ou erro contam como sem voz."""
    try:
        # Lista de argumentos fixa, sem shell e sem texto do usuário.
        resultado = subprocess.run(  # noqa: S603
            [sys.executable, "-I", "-c", CODIGO_SONDA],
            capture_output=True,
            timeout=TEMPO_SONDA_SEGUNDOS,
            check=False,
            env=ambiente_sem_segredos(),
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return resultado.returncode == 0


class SapiWindows:
    """Implementa `MotorSapi` (ver `voice/tts.py`) com o SpVoice do Windows."""

    def __init__(self) -> None:
        self._sonda: bool | None = None

    def disponivel(self) -> bool:
        """Há voz pt-BR? A sondagem roda isolada e o resultado fica guardado até o app fechar."""
        if sys.platform != "win32":
            return False
        if self._sonda is None:
            self._sonda = _sondar_em_processo_a_parte()
        return self._sonda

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
