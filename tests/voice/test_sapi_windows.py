"""Adaptador SAPI (F7-T07) com `comtypes` falso: o código do Windows roda aqui, sem Windows."""

import sys
import types
from pathlib import Path
from typing import Any

import pytest

from alfred.voice import sapi_windows as sw


class Token:
    def __init__(self, descricao: str, idiomas: str) -> None:
        self._descricao = descricao
        self._idiomas = idiomas

    def GetDescription(self) -> str:
        return self._descricao

    def GetAttribute(self, nome: str) -> str:
        assert nome == "Language"
        return self._idiomas


class SpVoiceFalso:
    tokens = [Token("Maria", "416"), Token("Jorge", "409"), Token("Ana", "416;809")]
    ultima_taxa: int | None = None
    voz_escolhida: Token | None = None
    falado: list[str] = []

    def GetVoices(self) -> list[Token]:
        return self.tokens

    @property
    def Rate(self) -> int:
        return self.ultima_taxa or 0

    @Rate.setter
    def Rate(self, valor: int) -> None:
        SpVoiceFalso.ultima_taxa = valor

    @property
    def Voice(self) -> Token | None:
        return self.voz_escolhida

    @Voice.setter
    def Voice(self, token: Token) -> None:
        SpVoiceFalso.voz_escolhida = token

    AudioOutputStream: Any = None

    def Speak(self, texto: str, flags: int = 0) -> None:
        assert flags == sw.SVSF_NAO_E_XML
        SpVoiceFalso.falado.append(texto)
        self.AudioOutputStream.escrever(b"WAV")


class StreamFalso:
    def __init__(self) -> None:
        self.caminho: str | None = None
        self.fechado = False
        self.conteudo = b""

    def Open(self, caminho: str, _modo: int) -> None:
        self.caminho = caminho

    def escrever(self, dados: bytes) -> None:
        self.conteudo += dados

    def Close(self) -> None:
        self.fechado = True


@pytest.fixture
def comtypes_falso(monkeypatch: pytest.MonkeyPatch) -> None:
    SpVoiceFalso.ultima_taxa = None
    SpVoiceFalso.voz_escolhida = None
    SpVoiceFalso.falado = []

    def criar(nome: str) -> Any:
        if nome == "SAPI.SpVoice":
            return SpVoiceFalso()
        if nome == "SAPI.SpFileStream":
            return StreamFalso()
        raise AssertionError(nome)

    client = types.SimpleNamespace(CreateObject=criar)
    comtypes = types.ModuleType("comtypes")
    comtypes.client = client  # type: ignore[attr-defined]
    comtypes.CoInitialize = lambda: None  # type: ignore[attr-defined]
    comtypes.CoUninitialize = lambda: None  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "comtypes", comtypes)
    monkeypatch.setitem(sys.modules, "comtypes.client", client)  # type: ignore[arg-type]
    monkeypatch.setattr(sys, "platform", "win32")


def test_fora_do_windows_nao_ha_voz(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    motor = sw.SapiWindows()

    assert motor.disponivel() is False
    assert list(motor.vozes()) == []


def test_lista_so_vozes_pt_br(comtypes_falso: None) -> None:
    motor = sw.SapiWindows()

    assert list(motor.vozes()) == ["Maria", "Ana"]


def test_sem_comtypes_as_vozes_falham_e_a_sonda_diz_que_nao(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setitem(sys.modules, "comtypes", None)
    with pytest.raises(ImportError):
        sw.SapiWindows().vozes()


def _sonda_falsa(monkeypatch: pytest.MonkeyPatch, resultado: object) -> list[list[str]]:
    chamadas: list[list[str]] = []

    def executar(comando: list[str], **_: object) -> object:
        chamadas.append(comando)
        if isinstance(resultado, BaseException):
            raise resultado
        return resultado

    monkeypatch.setattr(sw.subprocess, "run", executar)
    monkeypatch.setattr(sys, "platform", "win32")
    return chamadas


@pytest.mark.parametrize(
    ("resultado", "esperado"),
    [
        (types.SimpleNamespace(returncode=0), True),
        (types.SimpleNamespace(returncode=1), False),
        # Violação de acesso no COM (0xC0000005): o processo da sonda morre, o servidor não.
        (types.SimpleNamespace(returncode=-1073741819), False),
        (sw.subprocess.TimeoutExpired("python", 30), False),
        (FileNotFoundError("python"), False),
    ],
)
def test_a_sonda_roda_a_parte_e_queda_vira_sem_voz(
    monkeypatch: pytest.MonkeyPatch, resultado: object, esperado: bool
) -> None:
    chamadas = _sonda_falsa(monkeypatch, resultado)

    assert sw.SapiWindows().disponivel() is esperado
    assert chamadas[0][:3] == [sys.executable, "-I", "-c"]


def test_a_sonda_roda_uma_vez_so(monkeypatch: pytest.MonkeyPatch) -> None:
    chamadas = _sonda_falsa(monkeypatch, types.SimpleNamespace(returncode=0))
    motor = sw.SapiWindows()

    assert motor.disponivel() and motor.disponivel()
    assert len(chamadas) == 1


def test_fora_do_windows_a_sonda_nem_abre_processo(monkeypatch: pytest.MonkeyPatch) -> None:
    chamadas = _sonda_falsa(monkeypatch, types.SimpleNamespace(returncode=0))
    monkeypatch.setattr(sys, "platform", "linux")

    assert sw.SapiWindows().disponivel() is False
    assert chamadas == []


def test_falar_grava_wav_na_voz_escolhida(comtypes_falso: None, tmp_path: Path) -> None:
    destino = tmp_path / "fala.wav"

    sw.SapiWindows().falar_para_wav("Bom dia", destino, voz="Ana", velocidade=1.5)

    assert SpVoiceFalso.falado == ["Bom dia"]
    assert SpVoiceFalso.voz_escolhida is not None
    assert SpVoiceFalso.voz_escolhida.GetDescription() == "Ana"
    assert SpVoiceFalso.ultima_taxa == 5


def test_taxa_fica_dentro_dos_limites_da_sapi() -> None:
    assert sw._taxa(1.0) == 0
    assert sw._taxa(0.5) == -5
    assert sw._taxa(9.0) == 10
    assert sw._taxa(0.0) == -10
