"""Testes do pacote: importação, versão, dependência do OpenJarvis e entrada `main`."""

import pytest

import alfred
from alfred.app import MENSAGEM_EM_CONSTRUCAO, main


def test_versao_do_pacote() -> None:
    assert alfred.__version__ == "0.1.0"


def test_openjarvis_esta_instalado() -> None:
    import openjarvis

    assert openjarvis is not None


def test_main_mostra_mensagem_em_construcao(capsys: pytest.CaptureFixture[str]) -> None:
    main()

    assert capsys.readouterr().out.strip() == MENSAGEM_EM_CONSTRUCAO
