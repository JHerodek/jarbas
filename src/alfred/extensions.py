"""Registro único das extensões do Alfred sobre o OpenJarvis.

Todo registro (motores, conectores, ferramentas, canais) acontece nesta função,
para que fique fácil saber o que foi estendido. Na F1-T06 ainda não há extensões
próprias: o Alfred usa o motor de nuvem do OpenJarvis como está.
"""

from __future__ import annotations


def registrar_extensoes() -> tuple[str, ...]:
    """Registra as extensões do Alfred e devolve os nomes registrados."""
    return ()
