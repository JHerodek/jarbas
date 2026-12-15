"""Voz neural offline do Alfred com o Piper (pt-BR), sem depender da voz do Windows (FU-T06).

O Piper roda como **processo separado** (`python -m piper`), com argumentos fixos: o texto entra
pela entrada padrão e nunca por argumento de shell, `eval` ou similar. O modelo (`.onnx` e o
`.onnx.json` ao lado) vem no instalador e fica na pasta de dados do Alfred. Implementa `MotorSapi`
(ver `voice/tts.py`), então a rota de fala não sabe qual motor está por trás.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

from alfred.ambiente import ambiente_sem_segredos
from alfred.voice.tts import MotorSapi

TEMPO_LIMITE_SEGUNDOS = 60
# O `length_scale` do Piper é o inverso da velocidade: menor = mais rápido.
ESCALA_MINIMA = 0.5
ESCALA_MAXIMA = 2.0


def localizar_modelo(pasta: Path) -> Path | None:
    """Primeiro `.onnx` da pasta que tem o `.onnx.json` ao lado."""
    if not pasta.is_dir():
        return None
    for modelo in sorted(pasta.glob("*.onnx")):
        if modelo.with_name(modelo.name + ".json").is_file():
            return modelo
    return None


def _escala(velocidade: float) -> float:
    return max(ESCALA_MINIMA, min(ESCALA_MAXIMA, 1.0 / max(velocidade, 0.01)))


class PiperLocal:
    """Implementa `MotorSapi` com o Piper rodando em outro processo."""

    def __init__(self, pasta_modelos: Path, *, python: str | None = None) -> None:
        self._pasta = pasta_modelos
        self._python = python or sys.executable

    def disponivel(self) -> bool:
        return localizar_modelo(self._pasta) is not None

    def vozes(self) -> Sequence[str]:
        modelo = localizar_modelo(self._pasta)
        return [modelo.name.removesuffix(".onnx")] if modelo else []

    def falar_para_wav(self, texto: str, destino: Path, *, voz: str, velocidade: float) -> None:
        modelo = localizar_modelo(self._pasta)
        if modelo is None:
            raise RuntimeError("Modelo de voz do Piper não encontrado.")
        comando = [
            self._python,
            "-m",
            "piper",
            "--model",
            str(modelo),
            "--output-file",
            str(destino.resolve()),
            "--length-scale",
            f"{_escala(velocidade):.2f}",
        ]
        # Lista de argumentos fixa, sem shell: o texto só viaja pela entrada padrão.
        # `python -m` põe a pasta atual no caminho de módulos: roda numa pasta vazia, para que um
        # `piper.py` largado no diretório de trabalho do Alfred nunca seja carregado. O filho
        # também não herda as chaves de API do ambiente.
        with tempfile.TemporaryDirectory(prefix="alfred-piper-") as pasta_vazia:
            resultado = subprocess.run(  # noqa: S603
                comando,
                input=texto.encode("utf-8"),
                capture_output=True,
                timeout=TEMPO_LIMITE_SEGUNDOS,
                check=False,
                cwd=pasta_vazia,
                env=ambiente_sem_segredos(),
            )
        if resultado.returncode != 0 or not destino.is_file():
            detalhe = resultado.stderr.decode("utf-8", "replace")[-300:]
            raise RuntimeError(f"O Piper não gerou a fala: {detalhe}")


class MotorVoz:
    """Escolhe a voz: Piper embutido primeiro; sem ele, a voz pt-BR do Windows (SAPI)."""

    def __init__(self, piper: MotorSapi, sapi: MotorSapi) -> None:
        self._piper = piper
        self._sapi = sapi

    def _atual(self) -> MotorSapi:
        return self._piper if self._piper.disponivel() else self._sapi

    def disponivel(self) -> bool:
        return self._atual().disponivel()

    def vozes(self) -> Sequence[str]:
        return self._atual().vozes()

    def falar_para_wav(self, texto: str, destino: Path, *, voz: str, velocidade: float) -> None:
        self._atual().falar_para_wav(texto, destino, voz=voz, velocidade=velocidade)
