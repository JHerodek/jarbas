"""Testes da fala SAPI com motor falso: texto limpo, desligável, falha tratada, sem shell."""

from pathlib import Path
from typing import Any

import pytest

from alfred.voice import tts as voz
from alfred.voice.tts import ErroFala, TTSSapi, preparar_texto


class _MotorFalso:
    def __init__(self, *, responde: bool = True, falha: Exception | None = None) -> None:
        self.responde = responde
        self.falha = falha
        self.chamadas: list[dict[str, Any]] = []

    def disponivel(self) -> bool:
        return self.responde

    def vozes(self) -> list[str]:
        return ["Microsoft Maria - Portuguese (Brazil)"]

    def falar_para_wav(self, texto: str, destino: Path, *, voz: str, velocidade: float) -> None:
        self.chamadas.append({"texto": texto, "voz": voz, "velocidade": velocidade})
        if self.falha is not None:
            raise self.falha
        destino.write_bytes(b"RIFF-falso")


def _backend(tmp_path: Path, motor: _MotorFalso | None = None, **kw: Any) -> TTSSapi:
    return TTSSapi(motor or _MotorFalso(), tmp_path / "voz", **kw)


def test_sintetiza_wav_e_apaga_o_arquivo_temporario(tmp_path: Path) -> None:
    backend = _backend(tmp_path)

    resultado = backend.synthesize("Bom dia, Ana.")

    assert resultado.format == "wav"
    assert resultado.audio == b"RIFF-falso"
    assert resultado.voice_id == "Microsoft Maria - Portuguese (Brazil)"
    assert list((tmp_path / "voz").iterdir()) == []


def test_texto_com_controle_e_espacos_vira_texto_limpo(tmp_path: Path) -> None:
    motor = _MotorFalso()

    _backend(tmp_path, motor).synthesize("Oi\x00\x07   tudo\n\nbem")

    assert motor.chamadas[0]["texto"] == "Oi tudo bem"


def test_texto_longo_e_cortado_no_limite() -> None:
    assert len(preparar_texto("a" * (voz.MAX_CARACTERES + 50))) == voz.MAX_CARACTERES


def test_texto_vazio_e_recusado(tmp_path: Path) -> None:
    with pytest.raises(ErroFala, match="Não há texto"):
        _backend(tmp_path).synthesize("   \x00 ")


def test_fala_desligada_nao_chama_o_motor(tmp_path: Path) -> None:
    motor = _MotorFalso()
    backend = _backend(tmp_path, motor, habilitada=False)

    with pytest.raises(ErroFala, match="desligada"):
        backend.synthesize("oi")
    assert motor.chamadas == []
    assert backend.health() is False


def test_velocidade_fica_entre_os_limites(tmp_path: Path) -> None:
    motor = _MotorFalso()
    backend = _backend(tmp_path, motor)

    backend.synthesize("oi", speed=9.0)
    backend.synthesize("oi", speed=0.01)

    assert [c["velocidade"] for c in motor.chamadas] == [
        voz.VELOCIDADE_MAXIMA,
        voz.VELOCIDADE_MINIMA,
    ]


def test_formato_que_nao_e_wav_e_recusado(tmp_path: Path) -> None:
    with pytest.raises(ErroFala, match="WAV"):
        _backend(tmp_path).synthesize("oi", output_format="mp3")


def test_falha_do_motor_vira_erro_curto_sem_detalhe_interno(tmp_path: Path) -> None:
    motor = _MotorFalso(falha=OSError("caminho C:\\Users\\Ana\\secreto"))

    with pytest.raises(ErroFala) as info:
        _backend(tmp_path, motor).synthesize("oi")

    assert str(info.value) == "Não consegui falar agora."
    assert "secreto" not in str(info.value)


def test_vozes_e_saude_vem_do_motor(tmp_path: Path) -> None:
    backend = _backend(tmp_path, _MotorFalso(responde=False))

    assert backend.available_voices() == ["Microsoft Maria - Portuguese (Brazil)"]
    assert backend.health() is False
    assert _backend(tmp_path).health() is True
