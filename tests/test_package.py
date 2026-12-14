"""Testes do pacote: importação, versão e dependência do OpenJarvis."""

import alfred


def test_versao_do_pacote() -> None:
    assert alfred.__version__ == "0.1.0"


def test_openjarvis_importavel() -> None:
    import openjarvis

    assert openjarvis.__name__ == "openjarvis"
