"""CA-14 (F7-T07): /alfred/voz/falar com SAPI falso devolve WAV; sem SAPI, 503 em pt-BR.
/alfred/voz/ouvir com transcritor falso devolve só o texto e não chama subprocess."""

import subprocess
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from alfred.voice import rotas
from alfred.voice.rotas import MENSAGEM_SEM_FALA, registrar_rotas_voz

ORIGEM = "http://127.0.0.1:8765"
CABECALHO = {"Origin": ORIGEM}
WAV = b"RIFF\x00\x00\x00\x00WAVEfmt fake"


class SapiFalso:
    def __init__(self, disponivel: bool = True) -> None:
        self._disponivel = disponivel
        self.textos: list[str] = []

    def disponivel(self) -> bool:
        return self._disponivel

    def vozes(self) -> list[str]:
        return ["Maria pt-BR"] if self._disponivel else []

    def falar_para_wav(self, texto: str, destino: Path, *, voz: str, velocidade: float) -> None:
        self.textos.append(texto)
        destino.write_bytes(WAV)


class EscutaFalsa:
    def __init__(self, texto: str = "oi, Alfred") -> None:
        self.texto = texto
        self.recebidos: list[bytes] = []

    def supported_formats(self) -> list[str]:
        return ["wav"]

    def health(self) -> bool:
        return True

    def transcribe(self, audio: bytes, **_: Any) -> Any:
        self.recebidos.append(audio)
        return type("Resultado", (), {"text": self.texto})()


def _cliente(tmp_path: Path, motor: SapiFalso, escuta: EscutaFalsa) -> TestClient:
    app = FastAPI()
    registrar_rotas_voz(
        app,
        motor=motor,  # type: ignore[arg-type]
        pasta_temp=tmp_path / "voz",
        fabrica_escuta=lambda: escuta,  # type: ignore[arg-type,return-value]
        origens=frozenset({ORIGEM}),
    )
    return TestClient(app)


@pytest.fixture
def sem_subprocess(monkeypatch: pytest.MonkeyPatch) -> None:
    def proibido(*_: Any, **__: Any) -> None:
        raise AssertionError("A voz nunca pode chamar subprocess.")

    monkeypatch.setattr(subprocess, "run", proibido)
    monkeypatch.setattr(subprocess, "Popen", proibido)
    monkeypatch.setattr(subprocess, "call", proibido)


def test_falar_devolve_wav_e_apaga_o_temporario(tmp_path: Path) -> None:
    motor = SapiFalso()
    cliente = _cliente(tmp_path, motor, EscutaFalsa())

    resposta = cliente.post("/alfred/voz/falar", json={"texto": "Bom dia"}, headers=CABECALHO)

    assert resposta.status_code == 200
    assert resposta.headers["content-type"] == "audio/wav"
    assert resposta.content == WAV
    assert motor.textos == ["Bom dia"]
    assert list((tmp_path / "voz").glob("*.wav")) == []


def test_falar_sem_sapi_devolve_503_em_portugues(tmp_path: Path) -> None:
    cliente = _cliente(tmp_path, SapiFalso(disponivel=False), EscutaFalsa())

    resposta = cliente.post("/alfred/voz/falar", json={"texto": "Bom dia"}, headers=CABECALHO)

    assert resposta.status_code == 503
    assert resposta.json()["detail"] == MENSAGEM_SEM_FALA


def test_falar_recusa_texto_vazio_ou_longo(tmp_path: Path) -> None:
    cliente = _cliente(tmp_path, SapiFalso(), EscutaFalsa())

    vazio = cliente.post("/alfred/voz/falar", json={"texto": "   "}, headers=CABECALHO)
    longo = cliente.post("/alfred/voz/falar", json={"texto": "a" * 1001}, headers=CABECALHO)

    assert vazio.status_code == 422
    assert longo.status_code == 422


def test_falar_com_erro_do_sapi_vira_503(tmp_path: Path) -> None:
    class SapiQuebrado(SapiFalso):
        def falar_para_wav(self, *_: Any, **__: Any) -> None:
            raise OSError("driver travou")

    cliente = _cliente(tmp_path, SapiQuebrado(), EscutaFalsa())

    resposta = cliente.post("/alfred/voz/falar", json={"texto": "Oi"}, headers=CABECALHO)

    assert resposta.status_code == 503


def test_ouvir_devolve_so_o_texto_sem_subprocess(tmp_path: Path, sem_subprocess: None) -> None:
    escuta = EscutaFalsa("abre o e-mail de ontem")
    cliente = _cliente(tmp_path, SapiFalso(), escuta)

    resposta = cliente.post(
        "/alfred/voz/ouvir",
        content=WAV,
        headers={**CABECALHO, "Content-Type": "audio/wav"},
    )

    assert resposta.status_code == 200
    assert resposta.json() == {"texto": "abre o e-mail de ontem"}
    assert escuta.recebidos == [WAV]


def test_ouvir_audio_vazio_e_recusado(tmp_path: Path) -> None:
    cliente = _cliente(tmp_path, SapiFalso(), EscutaFalsa())

    resposta = cliente.post("/alfred/voz/ouvir", content=b"", headers=CABECALHO)

    assert resposta.status_code == 422


def test_ouvir_corpo_chunked_grande_e_recusado(tmp_path: Path) -> None:
    cliente = _cliente(tmp_path, SapiFalso(), EscutaFalsa())

    def pedacos() -> Any:
        for _ in range(3):
            yield b"x" * (rotas.MAX_BYTES_AUDIO // 2 + 1)

    resposta = cliente.post(
        "/alfred/voz/ouvir", content=pedacos(), headers={**CABECALHO, "Content-Type": "audio/wav"}
    )

    assert resposta.status_code == 422


def test_origem_estranha_nao_le_o_corpo(tmp_path: Path) -> None:
    escuta = EscutaFalsa()
    cliente = _cliente(tmp_path, SapiFalso(), escuta)

    resposta = cliente.post(
        "/alfred/voz/ouvir",
        content=WAV * 10,
        headers={"Origin": "https://site-estranho.example"},
    )

    assert resposta.status_code == 403
    assert escuta.recebidos == []


def test_ouvir_audio_grande_demais_e_recusado_sem_ler(tmp_path: Path) -> None:
    cliente = _cliente(tmp_path, SapiFalso(), EscutaFalsa())
    tamanho = rotas.MAX_BYTES_AUDIO + 1

    resposta = cliente.post(
        "/alfred/voz/ouvir",
        content=b"x" * 10,
        headers={**CABECALHO, "Content-Length": str(tamanho)},
    )

    assert resposta.status_code == 422


def test_disponivel_informa_fala_e_escuta(tmp_path: Path) -> None:
    cliente = _cliente(tmp_path, SapiFalso(), EscutaFalsa())

    resposta = cliente.get("/alfred/voz/disponivel", headers=CABECALHO)

    assert resposta.status_code == 200
    assert resposta.json()["falar"] is True
    assert set(resposta.json()) == {"falar", "ouvir"}


@pytest.mark.parametrize(
    ("metodo", "caminho"),
    [
        ("get", "/alfred/voz/disponivel"),
        ("post", "/alfred/voz/falar"),
        ("post", "/alfred/voz/ouvir"),
    ],
)
def test_origem_estranha_e_recusada(tmp_path: Path, metodo: str, caminho: str) -> None:
    cliente = _cliente(tmp_path, SapiFalso(), EscutaFalsa())

    cabecalho = {"Origin": "https://site-estranho.example"}
    if metodo == "get":
        resposta = cliente.get(caminho, headers=cabecalho)
    else:
        resposta = cliente.post(caminho, headers=cabecalho, json={"texto": "x"})

    assert resposta.status_code == 403


def test_disponivel_explica_por_que_nao_escuta(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cliente = _cliente(tmp_path, SapiFalso(), EscutaFalsa())
    monkeypatch.setattr(rotas, "_tem_faster_whisper", lambda: False)
    dados = cliente.get("/alfred/voz/disponivel", headers=CABECALHO).json()
    assert dados["ouvir"] is False
    assert dados["motivo_ouvir"] == rotas.MENSAGEM_SEM_ESCUTA

    monkeypatch.setattr(rotas, "_tem_faster_whisper", lambda: True)
    dados = cliente.get("/alfred/voz/disponivel", headers=CABECALHO).json()
    assert dados["ouvir"] is True
    assert "motivo_ouvir" not in dados


def test_ouvir_sem_backend_de_escuta_devolve_503_em_portugues(tmp_path: Path) -> None:
    app = FastAPI()

    def sem_whisper() -> Any:
        raise ImportError("faster_whisper")

    registrar_rotas_voz(
        app,
        motor=SapiFalso(),  # type: ignore[arg-type]
        pasta_temp=tmp_path / "voz",
        fabrica_escuta=sem_whisper,
        origens=frozenset({ORIGEM}),
    )
    resposta = TestClient(app).post(
        "/alfred/voz/ouvir", content=WAV, headers={**CABECALHO, "Content-Type": "audio/wav"}
    )

    assert resposta.status_code == 503
    assert resposta.json()["detail"] == rotas.MENSAGEM_SEM_ESCUTA


def test_a_fabrica_de_escuta_e_a_saude_da_fala_rodam_fora_do_laco(tmp_path: Path) -> None:
    import threading

    threads: dict[str, int] = {}

    class MotorQueAnotaAThread(SapiFalso):
        def disponivel(self) -> bool:
            threads["fala"] = threading.get_ident()
            return True

    def fabrica() -> Any:
        threads["escuta"] = threading.get_ident()
        return EscutaFalsa()

    laco: dict[str, int] = {}

    async def anotar_laco(request: Any, call_next: Any) -> Any:
        laco["id"] = threading.get_ident()
        return await call_next(request)

    app = FastAPI()
    app.middleware("http")(anotar_laco)
    registrar_rotas_voz(
        app,
        motor=MotorQueAnotaAThread(),  # type: ignore[arg-type]
        pasta_temp=tmp_path / "voz",
        fabrica_escuta=fabrica,
        origens=frozenset({ORIGEM}),
    )
    # `with`: um só laço de eventos para os dois pedidos. Sem ele, cada pedido cria (e destrói) um
    # laço novo e o identificador de uma thread morta pode ser reaproveitado por outra.
    with TestClient(app) as cliente:
        cliente.post("/alfred/voz/falar", json={"texto": "oi"}, headers=CABECALHO)
        cliente.post(
            "/alfred/voz/ouvir", content=WAV, headers={**CABECALHO, "Content-Type": "audio/wav"}
        )

    assert threads["fala"] != laco["id"]
    assert threads["escuta"] != laco["id"]


def test_nome_chamado_devolve_so_o_comando(tmp_path: Path, sem_subprocess: None) -> None:
    cliente = _cliente(tmp_path, SapiFalso(), EscutaFalsa("Alfred, que horas são?"))

    resposta = cliente.post("/alfred/voz/nome", content=WAV, headers=CABECALHO)

    assert resposta.json() == {"chamou": True, "comando": "que horas são?"}


def test_nome_nao_chamado_descarta_o_texto(tmp_path: Path) -> None:
    cliente = _cliente(tmp_path, SapiFalso(), EscutaFalsa("conversa qualquer na sala"))

    resposta = cliente.post("/alfred/voz/nome", content=WAV, headers=CABECALHO)

    assert resposta.json() == {"chamou": False, "comando": ""}
    assert "conversa" not in resposta.text


def test_nome_recusa_origem_estranha(tmp_path: Path) -> None:
    cliente = _cliente(tmp_path, SapiFalso(), EscutaFalsa())

    resposta = cliente.post("/alfred/voz/nome", content=WAV, headers={"Origin": "http://evil.com"})

    assert resposta.status_code == 403
