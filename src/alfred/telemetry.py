"""Telemetria local do Alfred: CPU, RAM, temperatura, tokens por segundo e latência (F6-T08).

Só lê o que a máquina e o próprio Alfred já sabem. Sem GPU/VRAM, porque a máquina-alvo não tem.
Temperatura é melhor esforço: o Windows normalmente não expõe sensores, então volta `None`.
Os relógios e leituras são injetados, para o teste não depender do tempo real.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import psutil


@dataclass(frozen=True)
class Recursos:
    """Uso de CPU e RAM neste instante. A temperatura é `None` quando não há sensor."""

    cpu_percentual: float
    ram_percentual: float
    ram_usada_mb: float
    ram_total_mb: float
    temperatura_c: float | None


def temperatura_c() -> float | None:
    """Maior temperatura lida pelos sensores, ou `None` quando o sistema não expõe nenhuma."""
    try:
        # Any: no Windows o psutil não tem sensors_temperatures (cai no AttributeError abaixo).
        modulo_psutil: Any = psutil
        sensores = modulo_psutil.sensors_temperatures()
    except (AttributeError, NotImplementedError, OSError):
        return None
    leituras = [t.current for lista in sensores.values() for t in lista if t.current]
    return max(leituras) if leituras else None


def coletar_recursos(
    cpu: Callable[[], float] = lambda: psutil.cpu_percent(interval=None),
    memoria: Callable[[], Any] = psutil.virtual_memory,
    temperatura: Callable[[], float | None] = temperatura_c,
) -> Recursos:
    """Lê CPU, RAM e temperatura. As funções de leitura são injetáveis para teste."""
    mem = memoria()
    return Recursos(
        cpu_percentual=float(cpu()),
        ram_percentual=float(mem.percent),
        ram_usada_mb=round(mem.used / (1024 * 1024), 1),
        ram_total_mb=round(mem.total / (1024 * 1024), 1),
        temperatura_c=temperatura(),
    )


@dataclass
class MedicaoResposta:
    """Tempos de uma resposta do motor: início, primeiro token, fim e quantidade de tokens."""

    motor: str
    inicio: float
    primeiro_token: float | None = None
    fim: float | None = None
    tokens: int = 0
    # Com streaming, a vazão conta do primeiro token. Sem ele (resposta inteira), conta do início.
    streaming: bool = True

    def latencia_primeiro_token_ms(self) -> float | None:
        if self.primeiro_token is None:
            return None
        return round((self.primeiro_token - self.inicio) * 1000, 1)

    def tokens_por_segundo(self) -> float | None:
        """Tokens por segundo até o fim da resposta. `None` sem dados suficientes."""
        if self.fim is None or self.tokens <= 0:
            return None
        if self.streaming:
            if self.primeiro_token is None:
                return None
            base = self.primeiro_token
        else:
            base = self.inicio
        duracao = self.fim - base
        if duracao <= 0:
            return None
        return round(self.tokens / duracao, 1)


@dataclass
class Telemetria:
    """Guarda a última resposta e as ferramentas em uso. Seguro entre threads."""

    relogio: Callable[[], float] = time.monotonic
    _trava: threading.Lock = field(default_factory=threading.Lock)
    _atual: MedicaoResposta | None = None
    _ultima: MedicaoResposta | None = None
    _ferramentas: set[str] = field(default_factory=set)

    def iniciar_resposta(self, motor: str, *, streaming: bool = True) -> None:
        with self._trava:
            self._atual = MedicaoResposta(motor=motor, inicio=self.relogio(), streaming=streaming)

    def primeiro_token(self) -> None:
        with self._trava:
            if self._atual is not None and self._atual.primeiro_token is None:
                self._atual.primeiro_token = self.relogio()

    def contar_tokens(self, quantidade: int = 1) -> None:
        with self._trava:
            if self._atual is not None and quantidade > 0:
                self._atual.tokens += quantidade

    def concluir_resposta(self) -> None:
        with self._trava:
            if self._atual is not None:
                self._atual.fim = self.relogio()
                self._ultima = self._atual
                self._atual = None

    def ferramenta_iniciada(self, nome: str) -> None:
        with self._trava:
            self._ferramentas.add(nome)

    def ferramenta_encerrada(self, nome: str) -> None:
        with self._trava:
            self._ferramentas.discard(nome)

    def instantaneo(self, recursos: Recursos) -> dict[str, Any]:
        """Foto para a interface: recursos, motor, velocidade, latência e ferramentas em uso."""
        with self._trava:
            ultima = self._ultima
            return {
                "cpu_percentual": recursos.cpu_percentual,
                "ram_percentual": recursos.ram_percentual,
                "ram_usada_mb": recursos.ram_usada_mb,
                "ram_total_mb": recursos.ram_total_mb,
                "temperatura_c": recursos.temperatura_c,
                "motor": ultima.motor if ultima else None,
                "tokens_por_segundo": ultima.tokens_por_segundo() if ultima else None,
                "latencia_primeiro_token_ms": (
                    ultima.latencia_primeiro_token_ms() if ultima else None
                ),
                "ferramentas_em_uso": sorted(self._ferramentas),
            }
