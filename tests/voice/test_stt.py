"""Testes da escuta com transcritor falso: a voz segue o caminho do chat e não executa nada."""

import subprocess
from typing import Any

import pytest
from openjarvis.speech._stubs import Segment, TranscriptionResult

from alfred.tools.confirm import ChamadaFerramenta, EstadoAcao, PortaoConfirmacao
from alfred.tools.registry import Ferramenta, TipoFerramenta
from alfred.voice import stt
from alfred.voice.stt import ErroEscuta, entrada_de_voz, limpar_transcricao, transcrever


class _TranscritorFalso:
    backend_id = "falso"
    supports_hotwords = False

    def __init__(
        self, texto: str = "bom dia", *, saudavel: bool = True, falha: Exception | None = None
    ) -> None:
        self.texto = texto
        self.saudavel = saudavel
        self.falha = falha
        self.chamadas: list[dict[str, Any]] = []

    def transcribe(
        self,
        audio: bytes,
        *,
        format: str = "wav",
        language: str | None = None,
        hotwords: str | None = None,
    ) -> TranscriptionResult:
        self.chamadas.append({"tamanho": len(audio), "format": format, "language": language})
        if self.falha is not None:
            raise self.falha
        return TranscriptionResult(
            text=self.texto, language=language, segments=[Segment(self.texto, 0.0, 1.0)]
        )

    def health(self) -> bool:
        return self.saudavel

    def supported_formats(self) -> list[str]:
        return ["wav", "mp3"]


AUDIO = b"RIFF" + b"\x00" * 100


def test_transcreve_em_portugues_e_limpa_o_texto() -> None:
    transcritor = _TranscritorFalso("  bom\x07 dia\n\nAna ")

    assert transcrever(transcritor, AUDIO) == "bom dia Ana"
    assert transcritor.chamadas[0]["language"] == "pt"
    assert transcritor.chamadas[0]["format"] == "wav"


@pytest.mark.parametrize(
    ("audio", "transcritor", "mensagem"),
    [
        (b"", _TranscritorFalso(), "Não ouvi nada"),
        (b"x" * (stt.MAX_BYTES_AUDIO + 1), _TranscritorFalso(), "longo demais"),
        (AUDIO, _TranscritorFalso(saudavel=False), "não está disponível"),
    ],
)
def test_recusa_audio_invalido_ou_backend_fora(
    audio: bytes, transcritor: _TranscritorFalso, mensagem: str
) -> None:
    with pytest.raises(ErroEscuta, match=mensagem):
        transcrever(transcritor, audio)


def test_formato_sem_wav_e_recusado() -> None:
    class _SemWav(_TranscritorFalso):
        def supported_formats(self) -> list[str]:
            return ["mp3"]

    with pytest.raises(ErroEscuta, match="WAV"):
        transcrever(_SemWav(), AUDIO)


def test_falha_do_backend_nao_vaza_detalhe() -> None:
    transcritor = _TranscritorFalso(falha=RuntimeError("caminho C:\\Users\\Ana\\modelo"))

    with pytest.raises(ErroEscuta) as info:
        transcrever(transcritor, AUDIO)

    assert str(info.value) == "Não consegui entender a fala agora."


def test_fala_vazia_depois_de_transcrever_e_recusada() -> None:
    with pytest.raises(ErroEscuta, match="Não ouvi nada"):
        entrada_de_voz(_TranscritorFalso("   "), AUDIO, lambda texto: texto)


def test_voz_segue_o_mesmo_caminho_da_mensagem_digitada() -> None:
    recebidas: list[str] = []

    resposta = entrada_de_voz(
        _TranscritorFalso("agenda de amanhã"), AUDIO, lambda t: recebidas.append(t) or "ok"
    )

    assert recebidas == ["agenda de amanhã"]
    assert resposta == "ok"


def test_comando_falado_nao_vira_shell(monkeypatch: pytest.MonkeyPatch) -> None:
    def proibido(*_a: Any, **_k: Any) -> None:
        raise AssertionError("voz não pode executar processo")

    monkeypatch.setattr(subprocess, "run", proibido)
    monkeypatch.setattr(subprocess, "Popen", proibido)
    recebidas: list[str] = []

    entrada_de_voz(_TranscritorFalso("apague tudo; rm -rf /"), AUDIO, recebidas.append)

    assert recebidas == ["apague tudo; rm -rf /"]


def test_acao_externa_pedida_por_voz_continua_pedindo_confirmacao() -> None:
    executadas: list[str] = []
    ferramenta = Ferramenta(
        nome="responder_email",
        tipo=TipoFerramenta.EXTERNA,
        descricao="responde",
        executor=lambda args: executadas.append(str(args)) or "enviado",
        descrever=lambda args: "Responder",
    )
    portao = PortaoConfirmacao({"responder_email": ferramenta})

    def enviar(texto: str) -> EstadoAcao:
        resultado = portao.solicitar(ChamadaFerramenta("responder_email", {"texto": texto}))
        assert resultado.acao is not None
        return portao.estado_de(resultado.acao.id)

    estado = entrada_de_voz(_TranscritorFalso("responda que sim"), AUDIO, enviar)

    assert estado is EstadoAcao.AGUARDANDO
    assert executadas == []


def test_limpar_transcricao_remove_controle_e_junta_espacos() -> None:
    assert limpar_transcricao("a\x00\tb\n c") == "a b c"
