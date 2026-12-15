from __future__ import annotations

import pytest

from alfred.voice.nome import DetectorPorTexto


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Alfred", ""),
        ("Alfred.", ""),
        ("Alfred, que horas são?", "que horas são?"),
        ("Ei Alfred, abre o relatório", "abre o relatório"),
        ("oi, alfred", ""),
        ("Alfredo, quanto é dois mais dois", "quanto é dois mais dois"),
        ("ÁLFRED manda um resumo", "manda um resumo"),
    ],
)
def test_reconhece_o_nome_no_comeco(texto: str, esperado: str) -> None:
    assert DetectorPorTexto().procurar(texto) == esperado


@pytest.mark.parametrize(
    "texto",
    [
        "",
        "alfândega fechada hoje",
        "que horas são",
        "eu falei com o alfred ontem",
        "muito obrigado alfred",
        "alfredinho vem cá",
    ],
)
def test_ignora_o_que_nao_chama_o_alfred(texto: str) -> None:
    assert DetectorPorTexto().procurar(texto) is None
