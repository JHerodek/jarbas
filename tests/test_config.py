"""Testes de `alfred.config`: pasta de dados, padrões desligados e chave do Gemini."""

from pathlib import Path

import platformdirs
import pytest

from alfred import config
from alfred.config import (
    SUBPASTAS_DADOS,
    ConfiguracaoAlfred,
    chave_gemini,
    criar_pastas,
    pasta_dados,
)


def test_pasta_dados_no_windows_usa_appdata() -> None:
    dados = pasta_dados(sistema="nt", appdata=r"C:\Users\ana\AppData\Roaming")

    assert dados == Path(r"C:\Users\ana\AppData\Roaming") / "Alfred"


def test_pasta_dados_no_windows_sem_appdata_usa_roaming_padrao(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(config.Path, "home", classmethod(lambda cls: tmp_path))

    dados = pasta_dados(sistema="nt", appdata="")

    assert dados == tmp_path / "AppData" / "Roaming" / "Alfred"


def test_pasta_dados_em_outros_sistemas_usa_platformdirs() -> None:
    dados = pasta_dados(sistema="posix")

    assert dados == Path(platformdirs.user_data_dir("Alfred", appauthor=False))


def test_criar_pastas_cria_subpastas_esperadas(tmp_path: Path) -> None:
    dados = tmp_path / "Alfred"

    criar_pastas(dados)
    criar_pastas(dados)  # idempotente

    assert SUBPASTAS_DADOS == ("browser-profile", "whatsapp-auth", "logs")
    for nome in SUBPASTAS_DADOS:
        assert (dados / nome).is_dir()


def test_configuracao_padrao_tem_integracoes_desligadas() -> None:
    configuracao = ConfiguracaoAlfred()

    assert configuracao.motor_ativo == "gemini"
    assert configuracao.modelos["gemini"] == "gemini-flash-lite-latest"
    assert configuracao.modelos["foundry"] == "qwen3-4b"
    assert configuracao.pasta_onedrive is None
    assert configuracao.integracoes.outlook_web is False
    assert configuracao.integracoes.teams_web is False
    assert configuracao.integracoes.whatsapp_baileys is False
    assert configuracao.integracoes.onedrive_folder is False


def test_configuracoes_padrao_nao_compartilham_estado() -> None:
    primeira = ConfiguracaoAlfred()
    segunda = ConfiguracaoAlfred()

    primeira.modelos["gemini"] = "outro"

    assert segunda.modelos["gemini"] == "gemini-flash-lite-latest"


def test_chave_gemini_lida_do_ambiente() -> None:
    assert chave_gemini(ambiente={"GEMINI_API_KEY": "  chave-ambiente  "}) == "chave-ambiente"


def test_chave_gemini_lida_do_ambiente_real(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "chave-real")

    assert chave_gemini() == "chave-real"


def test_chave_gemini_da_tabela_settings_quando_ambiente_vazio() -> None:
    assert chave_gemini(ambiente={}, guardado={"GEMINI_API_KEY": "chave-guardada"}) == (
        "chave-guardada"
    )


def test_chave_gemini_do_ambiente_tem_prioridade_sobre_settings() -> None:
    chave = chave_gemini(
        ambiente={"GEMINI_API_KEY": "do-ambiente"},
        guardado={"GEMINI_API_KEY": "guardada"},
    )

    assert chave == "do-ambiente"


def test_chave_gemini_ausente_devolve_none() -> None:
    assert chave_gemini(ambiente={}, guardado={}) is None


def test_chave_gemini_so_com_espacos_conta_como_ausente() -> None:
    assert chave_gemini(ambiente={"GEMINI_API_KEY": "   "}, guardado={}) is None
