"""Escuta do Alfred: fala do microfone vira texto e segue o mesmo caminho de uma mensagem digitada.

Decisão do usuário: modelo `base` do faster-whisper, em CPU, pelo backend do OpenJarvis
(`FasterWhisperBackend`, que já existe no pacote fixado). A voz nunca vira comando: o texto
transcrito é entregue a `enviar_mensagem`, a mesma função que recebe o texto digitado. Ferramentas
externas continuam pedindo confirmação na tela pelo portão (F2-T06).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from openjarvis.speech._stubs import SpeechBackend

MAX_BYTES_AUDIO = 10 * 1024 * 1024
MODELO_PADRAO = "base"
IDIOMA_PADRAO = "pt"
FORMATO = "wav"
MENSAGEM_VAZIA = "Não ouvi nada. Tente de novo, mais perto do microfone."


class ErroEscuta(Exception):
    """Áudio recusado ou transcrição indisponível. Mensagem curta, em pt-BR."""


def limpar_transcricao(texto: str) -> str:
    """Texto transcrito em uma linha, sem caracteres de controle."""
    return " ".join("".join(c for c in texto if c.isprintable() or c.isspace()).split())


def transcrever(backend: SpeechBackend, audio: bytes, *, idioma: str = IDIOMA_PADRAO) -> str:
    """Texto do áudio. Recusa áudio vazio, grande demais, formato errado ou backend indisponível."""
    if not audio:
        raise ErroEscuta(MENSAGEM_VAZIA)
    if len(audio) > MAX_BYTES_AUDIO:
        raise ErroEscuta("O áudio é longo demais. Fale uma frase de cada vez.")
    if FORMATO not in backend.supported_formats():
        raise ErroEscuta("O microfone precisa gravar em WAV.")
    if not backend.health():
        raise ErroEscuta("A escuta local não está disponível neste computador.")
    try:
        resultado = backend.transcribe(audio, format=FORMATO, language=idioma)
    except Exception as erro:
        raise ErroEscuta("Não consegui entender a fala agora.") from erro
    return limpar_transcricao(resultado.text)


def entrada_de_voz(
    backend: SpeechBackend,
    audio: bytes,
    enviar_mensagem: Callable[[str], Any],
    *,
    idioma: str = IDIOMA_PADRAO,
) -> Any:
    """Transcreve e envia o texto pelo mesmo caminho da mensagem digitada."""
    texto = transcrever(backend, audio, idioma=idioma)
    if not texto:
        raise ErroEscuta(MENSAGEM_VAZIA)
    return enviar_mensagem(texto)


def criar_backend_local(modelo: str = MODELO_PADRAO) -> SpeechBackend:
    """Backend local do OpenJarvis (faster-whisper, CPU). Import aqui por causa dos testes."""
    from openjarvis.speech.faster_whisper import FasterWhisperBackend

    return FasterWhisperBackend(model_size=modelo, device="cpu", compute_type="int8")
