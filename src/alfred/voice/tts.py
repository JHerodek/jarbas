"""Fala do Alfred com a voz do Windows (SAPI), pela API de voz, sem shell (F6-T06).

Decisão do usuário: SAPI pt-BR (offline, sem custo). O texto nunca vai para `subprocess`,
`eval` ou comando de shell: entra como argumento de uma função Python que chama a API.
O motor SAPI é injetado (`MotorSapi`). A implementação real no Windows (comtypes na API COM)
não é verificável neste contêiner: fica para teste manual no Windows.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from openjarvis.speech.tts import TTSBackend, TTSResult

MAX_CARACTERES = 1000
VELOCIDADE_MINIMA = 0.5
VELOCIDADE_MAXIMA = 2.0
TAXA_PADRAO = 22050
_CONTROLE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class ErroFala(Exception):
    """Fala recusada ou indisponível. A mensagem é curta e em pt-BR."""


class MotorSapi(Protocol):
    def disponivel(self) -> bool:
        """Se a voz do Windows responde."""

    def vozes(self) -> Sequence[str]:
        """Vozes pt-BR instaladas."""

    def falar_para_wav(self, texto: str, destino: Path, *, voz: str, velocidade: float) -> None:
        """Grava a fala em `destino` (WAV). Só recebe texto limpo por `preparar_texto`."""


def preparar_texto(texto: str) -> str:
    """Texto pronto para falar: sem caracteres de controle, espaços juntados, com limite."""
    limpo = " ".join(_CONTROLE.sub(" ", texto).split())
    if not limpo:
        raise ErroFala("Não há texto para falar.")
    return limpo[:MAX_CARACTERES]


def _velocidade(valor: float) -> float:
    return min(max(valor, VELOCIDADE_MINIMA), VELOCIDADE_MAXIMA)


# OpenJarvis não tem tipos para o pacote: a herança de Any é esperada (ver rules/code-style.md).
class TTSSapi(TTSBackend):  # type: ignore[misc]
    """Backend de fala pela voz do Windows. Pode ser desligado pelo usuário."""

    backend_id = "sapi"

    def __init__(self, motor: MotorSapi, pasta_temp: Path, *, habilitada: bool = True) -> None:
        self._motor = motor
        self._pasta_temp = pasta_temp
        self.habilitada = habilitada

    def synthesize(
        self,
        text: str,
        *,
        voice_id: str = "",
        speed: float = 1.0,
        output_format: str = "wav",
    ) -> TTSResult:
        if not self.habilitada:
            raise ErroFala("A fala está desligada nas configurações.")
        if output_format != "wav":
            raise ErroFala("A voz do Windows gera apenas WAV.")
        texto = preparar_texto(text)
        vozes = list(self._motor.vozes())
        voz = voice_id or (vozes[0] if vozes else "")
        self._pasta_temp.mkdir(parents=True, exist_ok=True)
        destino = self._pasta_temp / f"fala-{uuid.uuid4().hex}.wav"
        try:
            self._motor.falar_para_wav(texto, destino, voz=voz, velocidade=_velocidade(speed))
            audio = destino.read_bytes()
        except ErroFala:
            raise
        except Exception as erro:
            raise ErroFala("Não consegui falar agora.") from erro
        finally:
            destino.unlink(missing_ok=True)
        return TTSResult(
            audio=audio,
            format="wav",
            voice_id=voz,
            sample_rate=TAXA_PADRAO,
            metadata={"caracteres": len(texto)},
        )

    def available_voices(self) -> list[str]:
        return [str(voz) for voz in self._motor.vozes()]

    def health(self) -> bool:
        return self.habilitada and bool(self._motor.disponivel())
