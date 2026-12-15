"""Rotas de voz do app (F7-T07): falar, ouvir e disponibilidade (`/alfred/voz/*`).

A escuta devolve só o texto transcrito. Quem chama (a interface) põe o texto na caixa e o envia pelo
`/alfred/chat`, como mensagem digitada. Nada aqui chama shell, `subprocess` ou `eval`.
A origem é conferida antes de ler o corpo, e o corpo do áudio tem teto de tamanho na leitura.
"""

from __future__ import annotations

import importlib.util
import logging
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request, Response
from openjarvis.speech._stubs import SpeechBackend
from starlette.concurrency import run_in_threadpool

from alfred.chat import conferir_origem
from alfred.voice.nome import DetectorDeNome, DetectorPorTexto
from alfred.voice.stt import MAX_BYTES_AUDIO, ErroEscuta, transcrever
from alfred.voice.tts import MAX_CARACTERES, ErroFala, MotorSapi, TTSSapi

MENSAGEM_SEM_FALA = "A fala não está disponível neste computador. Sigo só em texto."
MENSAGEM_AUDIO_LONGO = "O áudio é longo demais. Fale uma frase de cada vez."


_log = logging.getLogger(__name__)
MENSAGEM_SEM_ESCUTA = (
    "O reconhecimento de voz (faster-whisper) não está instalado neste computador. "
    "Reinstale o Alfred ou rode a instalação de novo."
)


def _tem_faster_whisper() -> bool:
    return importlib.util.find_spec("faster_whisper") is not None


async def _ler_audio_limitado(request: Request) -> bytes:
    """Lê o corpo em pedaços e para ao passar do teto, mesmo sem Content-Length."""
    tamanho = request.headers.get("content-length")
    if tamanho is not None and tamanho.isdigit() and int(tamanho) > MAX_BYTES_AUDIO:
        raise HTTPException(status_code=422, detail=MENSAGEM_AUDIO_LONGO)
    partes: list[bytes] = []
    lido = 0
    async for pedaco in request.stream():
        lido += len(pedaco)
        if lido > MAX_BYTES_AUDIO:
            raise HTTPException(status_code=422, detail=MENSAGEM_AUDIO_LONGO)
        partes.append(pedaco)
    return b"".join(partes)


def registrar_rotas_voz(
    app: FastAPI,
    *,
    motor: MotorSapi,
    pasta_temp: Path,
    fabrica_escuta: Callable[[], SpeechBackend],
    origens: frozenset[str],
    detector_de_nome: DetectorDeNome | None = None,
) -> None:
    """Monta as rotas de voz. `fabrica_escuta` cria o transcritor uma vez, na primeira escuta."""
    fala = TTSSapi(motor, pasta_temp)
    detector = detector_de_nome or DetectorPorTexto()
    escuta: list[SpeechBackend] = []
    trava = threading.Lock()

    # Limpa WAVs que uma queda do app possa ter deixado para trás.
    if pasta_temp.is_dir():
        for sobra in pasta_temp.glob("fala-*.wav"):
            sobra.unlink(missing_ok=True)

    def backend_de_escuta() -> SpeechBackend:
        with trava:
            if not escuta:
                escuta.append(fabrica_escuta())
            return escuta[0]

    @app.get("/alfred/voz/disponivel")
    def disponivel(request: Request) -> dict[str, bool | str]:
        conferir_origem(request, origens)
        ouvir = _tem_faster_whisper()
        resposta: dict[str, bool | str] = {"falar": fala.health(), "ouvir": ouvir}
        if not ouvir:
            # Dá à tela o motivo de a escuta não funcionar, em vez de só desligar o botão.
            resposta["motivo_ouvir"] = MENSAGEM_SEM_ESCUTA
        return resposta

    @app.post("/alfred/voz/falar")
    async def falar(request: Request) -> Response:
        conferir_origem(request, origens)
        try:
            corpo: Any = await request.json()
        except ValueError as erro:
            raise HTTPException(status_code=422, detail="Envie o texto em JSON.") from erro
        texto = corpo.get("texto") if isinstance(corpo, dict) else None
        if not isinstance(texto, str) or not texto.strip():
            raise HTTPException(status_code=422, detail="Informe o texto para falar.")
        if len(texto) > MAX_CARACTERES:
            raise HTTPException(
                status_code=422,
                detail=f"O texto para falar tem no máximo {MAX_CARACTERES} caracteres.",
            )
        # `health` pode rodar a sonda da voz do Windows (processo à parte, até 30 s): fora do laço.
        if not await run_in_threadpool(fala.health):
            raise HTTPException(status_code=503, detail=MENSAGEM_SEM_FALA)
        try:
            resultado = await run_in_threadpool(fala.synthesize, texto)
        except ErroFala as erro:
            raise HTTPException(status_code=503, detail=str(erro)) from erro
        return Response(content=resultado.audio, media_type="audio/wav")

    @app.post("/alfred/voz/ouvir")
    async def ouvir(request: Request) -> dict[str, str]:
        conferir_origem(request, origens)
        audio = await _ler_audio_limitado(request)
        try:
            # A primeira escuta carrega (ou baixa) o modelo: demora e não pode parar o servidor.
            backend = await run_in_threadpool(backend_de_escuta)
        except Exception as erro:  # sem faster-whisper, modelo ausente ou falha ao carregar
            _log.warning("Escuta indisponível: %s", type(erro).__name__)
            raise HTTPException(status_code=503, detail=MENSAGEM_SEM_ESCUTA) from erro
        try:
            texto = await run_in_threadpool(transcrever, backend, audio)
        except ErroEscuta as erro:
            raise HTTPException(status_code=422, detail=str(erro)) from erro
        return {"texto": texto}

    @app.post("/alfred/voz/nome")
    async def chamar_pelo_nome(request: Request) -> dict[str, bool | str]:
        """Escuta contínua: diz se o trecho começa com "Alfred"; sem o nome, descarta o texto."""
        conferir_origem(request, origens)
        audio = await _ler_audio_limitado(request)
        try:
            backend = await run_in_threadpool(backend_de_escuta)
        except Exception as erro:
            _log.warning("Escuta indisponível: %s", type(erro).__name__)
            raise HTTPException(status_code=503, detail=MENSAGEM_SEM_ESCUTA) from erro
        try:
            texto = await run_in_threadpool(transcrever, backend, audio)
        except ErroEscuta:
            return {"chamou": False, "comando": ""}  # trecho sem fala útil: segue escutando
        comando = detector.procurar(texto)
        if comando is None:
            return {"chamou": False, "comando": ""}
        return {"chamou": True, "comando": comando}
