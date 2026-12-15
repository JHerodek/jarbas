"""Escolha automática do modelo Gemini mais rápido que responde com a chave do usuário.

O Google aposenta nomes de modelo para contas novas (o `gemini-2.5-flash` passou a dar 404), então
o Alfred não fixa um só: mede os candidatos em paralelo com uma pergunta fixa e curta (nenhum
conteúdo do usuário vai nessa medição) e usa o mais rápido que respondeu. A medição se repete de
tempos em tempos, para o app acompanhar o que estiver disponível.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass
from typing import Any, Protocol

import httpx
from openjarvis.core.types import Message
from openjarvis.engine._stubs import InferenceEngine

# Em ordem de preferência: vale em caso de empate. O primeiro é o alias do Google do Flash Lite
# vigente; é também o padrão do preset quando a medição não consegue rodar.
MODELOS_GEMINI: tuple[str, ...] = (
    "gemini-flash-lite-latest",
    "gemini-flash-latest",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3-flash-preview",
)
PERGUNTA_DE_TESTE = "Responda só: ok"
LIMITE_SEGUNDOS = 12.0
# O primeiro candidato (o alias latest) só perde para outro que responda pelo menos 30% mais rápido.
MARGEM_DO_PREFERIDO = 0.30
INTERVALO_REAVALIACAO_SEGUNDOS = 7 * 24 * 60 * 60  # semanal
ESPERA_MINIMA_SEGUNDOS = 5 * 60  # entre uma reavaliação pedida por falha e a anterior

URL_MODELOS = "https://generativelanguage.googleapis.com/v1beta/models"
# Fora da conta: voz, imagem, áudio ao vivo, embeddings e variantes que não servem ao chat.
_EXCLUIR = ("tts", "image", "live", "audio", "embed", "omni", "robotics", "computer-use", "custom")
_MAXIMO_CANDIDATOS = 10
_PADRAO_VERSAO = re.compile(r"gemini-(\d+(?:\.\d+)?)")

Medidor = Callable[[InferenceEngine, str], float | None]


_log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Escolha:
    """Modelo escolhido e os tempos (em segundos) dos que responderam."""

    modelo: str
    tempos: dict[str, float]


class _ComModeloDaNuvem(Protocol):
    def definir_modelo_nuvem(self, modelo: str) -> None: ...


def _versao(modelo: str) -> float:
    achado = _PADRAO_VERSAO.search(modelo)
    return float(achado.group(1)) if achado else 0.0


def descobrir_candidatos(
    chave: str | None,
    *,
    cliente: httpx.Client | None = None,
    fixos: Sequence[str] = MODELOS_GEMINI,
) -> list[str]:
    """Os modelos fixos mais os Flash novos que a API do Google lista para essa chave.

    Falha de rede, chave inválida ou resposta estranha deixam só os fixos: a descoberta nunca
    impede a escolha. A chave vai no cabeçalho e não é registrada em lugar nenhum.
    """
    candidatos = list(fixos)
    if not chave:
        return candidatos
    dono = cliente is None
    http = cliente or httpx.Client(timeout=10.0)
    try:
        resposta = http.get(
            URL_MODELOS, headers={"x-goog-api-key": chave}, params={"pageSize": 200}
        )
        resposta.raise_for_status()
        itens: list[Any] = resposta.json().get("models") or []
    except (httpx.HTTPError, ValueError, AttributeError):
        return candidatos
    finally:
        if dono:
            http.close()
    novos: list[str] = []
    for item in itens:
        if not isinstance(item, dict):
            continue
        nome = str(item.get("name", "")).removeprefix("models/")
        metodos = item.get("supportedGenerationMethods") or []
        if (
            nome.startswith("gemini-")
            and "flash" in nome
            and "generateContent" in metodos
            and not any(trecho in nome for trecho in _EXCLUIR)
            and nome not in candidatos
            and nome not in novos
        ):
            novos.append(nome)
    novos.sort(key=_versao, reverse=True)
    return (candidatos + novos)[:_MAXIMO_CANDIDATOS]


def medir(
    motor: InferenceEngine,
    modelo: str,
    relogio: Callable[[], float] = time.perf_counter,
) -> float | None:
    """Tempo de uma resposta curta do modelo, ou None se ele falhou (404, cota, rede)."""
    inicio = relogio()
    try:
        motor.generate(
            [Message(role="user", content=PERGUNTA_DE_TESTE)],
            model=modelo,
            temperature=0.0,
            max_tokens=16,
        )
    except Exception:
        return None
    return relogio() - inicio


def escolher_mais_rapido(
    motor: InferenceEngine,
    candidatos: Sequence[str] = MODELOS_GEMINI,
    *,
    limite: float = LIMITE_SEGUNDOS,
    medidor: Medidor = medir,
    margem: float = MARGEM_DO_PREFERIDO,
) -> Escolha | None:
    """Mede os candidatos em paralelo e escolhe um que respondeu dentro do limite.

    O primeiro candidato é o preferido: só perde para outro que responda pelo menos `margem`
    (30%) mais rápido, para o modelo não mudar por diferença de ruído. Se o preferido não
    respondeu, vale o mais rápido dos outros (empate para o que vem antes). Sem nenhum que
    responda, devolve None.
    """
    pool = ThreadPoolExecutor(max_workers=max(1, len(candidatos)))
    futuros = {pool.submit(medidor, motor, modelo): modelo for modelo in candidatos}
    prontos, _ = wait(futuros, timeout=limite)
    pool.shutdown(wait=False, cancel_futures=True)
    tempos: dict[str, float] = {}
    for futuro in prontos:
        tempo = futuro.result()
        if tempo is not None:
            tempos[futuros[futuro]] = tempo
    if not tempos:
        return None
    modelo = min(tempos, key=lambda m: (tempos[m], list(candidatos).index(m)))
    preferido = candidatos[0] if candidatos else None
    if preferido in tempos and tempos[modelo] > tempos[preferido] * (1 - margem):
        modelo = preferido
    return Escolha(modelo, tempos)


class Reavaliador:
    """Refaz a escolha do modelo toda semana e logo que o modelo falha.

    `pedir()` (chamado quando a nuvem falha) acorda a reavaliação, no máximo uma a cada
    `espera_minima` segundos, para uma queda de rede não virar uma rajada de medições.
    """

    def __init__(
        self,
        roteador: _ComModeloDaNuvem,
        motor: InferenceEngine,
        *,
        escolher: Callable[[InferenceEngine], Escolha | None],
        intervalo: float = INTERVALO_REAVALIACAO_SEGUNDOS,
        espera_minima: float = ESPERA_MINIMA_SEGUNDOS,
        relogio: Callable[[], float] = time.monotonic,
    ) -> None:
        self._roteador = roteador
        self._motor = motor
        self._escolher = escolher
        self._intervalo = intervalo
        self._espera_minima = espera_minima
        self._relogio = relogio
        self._pedido = threading.Event()
        self._parar = threading.Event()
        self._ultima: float | None = None

    def pedir(self) -> None:
        """Pede uma reavaliação (por exemplo, porque o modelo atual falhou)."""
        self._pedido.set()

    def parar(self) -> None:
        self._parar.set()
        self._pedido.set()

    def executar(self) -> Escolha | None:
        """Mede agora e aplica o resultado no roteador."""
        escolha = self._escolher(self._motor)
        self._ultima = self._relogio()
        if escolha is not None:
            self._roteador.definir_modelo_nuvem(escolha.modelo)
        return escolha

    def _recente(self) -> bool:
        return self._ultima is not None and self._relogio() - self._ultima < self._espera_minima

    def _ciclo(self) -> None:
        while not self._parar.is_set():
            pedido = self._pedido.wait(self._intervalo)
            if self._parar.is_set():
                return
            self._pedido.clear()
            if pedido and self._recente():
                continue
            try:
                self.executar()
            except Exception:  # um ciclo ruim não pode matar a reavaliação para sempre
                _log.exception("Falha ao reavaliar o modelo mais rápido; tenta no próximo ciclo.")

    def iniciar(self) -> threading.Thread:
        fio = threading.Thread(target=self._ciclo, name="alfred-modelo-rapido", daemon=True)
        fio.start()
        return fio


def escolher_com_descoberta(
    motor: InferenceEngine,
    chave: str | None,
    *,
    cliente: httpx.Client | None = None,
    medidor: Medidor = medir,
    limite: float = LIMITE_SEGUNDOS,
) -> Escolha | None:
    """Descobre os modelos disponíveis para a chave e escolhe o mais rápido entre eles."""
    candidatos = descobrir_candidatos(chave, cliente=cliente)
    return escolher_mais_rapido(motor, candidatos, limite=limite, medidor=medidor)
