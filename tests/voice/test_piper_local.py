"""Voz Piper: escolha do motor, localização do modelo e chamada do processo (sem modelo real)."""

import stat
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest

from alfred.voice.piper_local import (
    ESCALA_MAXIMA,
    ESCALA_MINIMA,
    MotorVoz,
    PiperLocal,
    _escala,
    localizar_modelo,
)


def _modelo(pasta: Path, nome: str = "pt_BR-teste-medium", *, com_json: bool = True) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    onnx = pasta / f"{nome}.onnx"
    onnx.write_bytes(b"x")
    if com_json:
        (pasta / f"{nome}.onnx.json").write_text("{}", encoding="utf-8")
    return onnx


def test_localizar_modelo_exige_o_json_ao_lado(tmp_path: Path) -> None:
    assert localizar_modelo(tmp_path / "nao-existe") is None
    _modelo(tmp_path / "sem-json", com_json=False)
    assert localizar_modelo(tmp_path / "sem-json") is None
    onnx = _modelo(tmp_path / "ok")
    assert localizar_modelo(tmp_path / "ok") == onnx


def test_disponivel_e_vozes_seguem_o_modelo(tmp_path: Path) -> None:
    motor = PiperLocal(tmp_path / "voz")
    assert motor.disponivel() is False
    assert motor.vozes() == []
    _modelo(tmp_path / "voz")
    assert motor.disponivel() is True
    assert motor.vozes() == ["pt_BR-teste-medium"]


def test_escala_inverte_a_velocidade_e_respeita_limites() -> None:
    assert _escala(1.0) == pytest.approx(1.0)
    assert _escala(2.0) == pytest.approx(0.5)
    assert _escala(0.0) == ESCALA_MAXIMA
    assert _escala(100.0) == ESCALA_MINIMA


def test_sem_modelo_falar_levanta_erro(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="Modelo de voz"):
        PiperLocal(tmp_path).falar_para_wav("oi", tmp_path / "a.wav", voz="", velocidade=1.0)


def test_modelo_invalido_vira_erro_sem_derrubar_o_app(tmp_path: Path) -> None:
    _modelo(tmp_path / "voz")  # `.onnx` de mentira: o Piper real recusa
    with pytest.raises(RuntimeError, match="Piper não gerou"):
        PiperLocal(tmp_path / "voz").falar_para_wav(
            "oi", tmp_path / "a.wav", voz="", velocidade=1.0
        )


@pytest.mark.skipif(sys.platform == "win32", reason="usa um script sh como Python falso")
def test_texto_vai_pela_entrada_padrao_e_nunca_por_argumento(tmp_path: Path) -> None:
    falso = tmp_path / "python-falso"
    falso.write_text(
        "#!/bin/sh\n"
        'while [ $# -gt 0 ]; do case "$1" in --output-file) out="$2";; '
        '--length-scale) esc="$2";; esac; shift; done\n'
        'cat > "$out.entrada"; echo "$esc" > "$out.escala"; printf RIFFfake > "$out"\n',
        encoding="utf-8",
    )
    falso.chmod(falso.stat().st_mode | stat.S_IEXEC)
    _modelo(tmp_path / "voz")
    destino = tmp_path / "fala.wav"
    texto = 'olá; $(rm -rf /) `id` "aspas"'

    PiperLocal(tmp_path / "voz", python=str(falso)).falar_para_wav(
        texto, destino, voz="x", velocidade=2.0
    )

    assert destino.read_bytes() == b"RIFFfake"
    assert Path(f"{destino}.entrada").read_text(encoding="utf-8") == texto
    assert Path(f"{destino}.escala").read_text().strip() == "0.50"


class _Falso:
    def __init__(self, nome: str, *, ativo: bool) -> None:
        self.nome = nome
        self.ativo = ativo
        self.falou: list[str] = []

    def disponivel(self) -> bool:
        return self.ativo

    def vozes(self) -> Sequence[str]:
        return [self.nome]

    def falar_para_wav(self, texto: str, destino: Path, *, voz: str, velocidade: float) -> None:
        self.falou.append(texto)


def test_motor_prefere_o_piper_e_cai_para_o_windows(tmp_path: Path) -> None:
    piper = _Falso("piper", ativo=True)
    sapi = _Falso("windows", ativo=True)
    motor = MotorVoz(piper, sapi)
    assert motor.vozes() == ["piper"]
    motor.falar_para_wav("a", tmp_path / "a.wav", voz="", velocidade=1.0)
    assert piper.falou == ["a"] and sapi.falou == []

    piper.ativo = False
    assert motor.vozes() == ["windows"]
    motor.falar_para_wav("b", tmp_path / "b.wav", voz="", velocidade=1.0)
    assert sapi.falou == ["b"]

    sapi.ativo = False
    assert motor.disponivel() is False
