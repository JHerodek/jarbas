"""Ambiente dos processos filhos: chaves de API ficam de fora."""

from __future__ import annotations

import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from alfred.ambiente import ambiente_sem_segredos, e_segredo
from alfred.engines import foundry
from alfred.tools import sistema
from alfred.voice.piper_local import PiperLocal

SEGREDOS = {
    "GEMINI_API_KEY": "g-segredo",
    "OPENAI_API_KEY": "o-segredo",
    "ANTHROPIC_API_KEY": "a-segredo",
    "GOOGLE_API_KEY": "go-segredo",
    "GITHUB_TOKEN": "gh-segredo",
    "MINHA_SENHA_PASSWORD": "p-segredo",
    "client_secret": "c-segredo",
}
COMUNS = {"PATH": "/usr/bin", "SYSTEMROOT": "/sistema", "HOME": "/home/x", "LANG": "pt_BR"}


def test_remove_so_o_que_tem_cara_de_segredo() -> None:
    limpo = ambiente_sem_segredos({**COMUNS, **SEGREDOS})

    assert limpo == COMUNS
    assert all(e_segredo(nome) for nome in SEGREDOS)
    assert not any(e_segredo(nome) for nome in COMUNS)


def test_o_padrao_e_o_ambiente_do_processo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "g-segredo")
    monkeypatch.setenv("ALFRED_TESTE_COMUM", "ok")

    limpo = ambiente_sem_segredos()

    assert "GEMINI_API_KEY" not in limpo
    assert limpo["ALFRED_TESTE_COMUM"] == "ok"


def test_comando_do_sistema_nao_herda_chaves(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "g-segredo")
    visto: dict[str, Any] = {}

    def falso_run(comando: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        visto.update(kwargs)
        return subprocess.CompletedProcess(comando, 0, "", "")

    monkeypatch.setattr(sistema.subprocess, "run", falso_run)

    sistema.executar_comando(["comando-falso"])

    assert "GEMINI_API_KEY" not in visto["env"]


def test_foundry_cli_nao_herda_chaves(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "o-segredo")
    visto: dict[str, Any] = {}

    def falso_run(comando: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        visto.update(kwargs)
        return subprocess.CompletedProcess(comando, 0, "", "")

    foundry._rodar(foundry.COMANDO_STATUS, falso_run, 5.0)

    assert "OPENAI_API_KEY" not in visto["env"]


@pytest.mark.skipif(sys.platform == "win32", reason="usa um script sh como Python falso")
def test_piper_roda_numa_pasta_vazia_e_sem_chaves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "g-segredo")
    monkeypatch.chdir(tmp_path)
    (tmp_path / "piper.py").write_text("raise SystemExit('carregado do cwd do Alfred')")
    falso = tmp_path / "python-falso"
    falso.write_text(
        "#!/bin/sh\n"
        'while [ $# -gt 0 ]; do case "$1" in --output-file) out="$2";; esac; shift; done\n'
        'pwd > "$out.cwd"; env > "$out.env"; cat > /dev/null; printf RIFFfake > "$out"\n',
        encoding="utf-8",
    )
    falso.chmod(falso.stat().st_mode | stat.S_IEXEC)
    pasta_voz = tmp_path / "voz"
    pasta_voz.mkdir()
    (pasta_voz / "v.onnx").write_bytes(b"x")
    (pasta_voz / "v.onnx.json").write_text("{}")
    destino = tmp_path / "fala.wav"

    PiperLocal(pasta_voz, python=str(falso)).falar_para_wav("oi", destino, voz="v", velocidade=1.0)

    cwd = Path(f"{destino}.cwd").read_text().strip()
    assert Path(cwd).resolve() != tmp_path.resolve()
    assert "GEMINI_API_KEY" not in Path(f"{destino}.env").read_text()
