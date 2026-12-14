"""Testes do atalho "abrir Claude": só abre o endereço fixo, com o navegador mockado."""

import pytest

from alfred.tools import open_claude
from alfred.tools.open_claude import (
    MENSAGEM_ABERTA,
    MENSAGEM_FALHA,
    URL_CLAUDE,
    abrir_claude,
    criar_ferramenta_abrir_claude,
)
from alfred.tools.registry import TipoFerramenta


def test_abre_exatamente_o_endereco_do_claude() -> None:
    abertos: list[str] = []

    resposta = abrir_claude(lambda url: abertos.append(url) or True)

    assert abertos == ["https://claude.ai"] == [URL_CLAUDE]
    assert resposta == MENSAGEM_ABERTA


def test_navegador_que_recusa_mostra_o_endereco_para_copiar() -> None:
    resposta = abrir_claude(lambda url: False)

    assert resposta == MENSAGEM_FALHA
    assert "https://claude.ai" in resposta


def test_erro_do_navegador_nao_derruba_o_app() -> None:
    def quebra(url: str) -> bool:
        raise OSError("sem navegador configurado")

    assert abrir_claude(quebra) == MENSAGEM_FALHA


def test_ferramenta_e_de_leitura_e_nao_recebe_argumentos() -> None:
    abertos: list[str] = []
    ferramenta = criar_ferramenta_abrir_claude(lambda url: abertos.append(url) or True)

    assert ferramenta.tipo is TipoFerramenta.LEITURA
    assert ferramenta.executor({}) == MENSAGEM_ABERTA
    assert abertos == ["https://claude.ai"]
    assert "claude.ai" in ferramenta.descrever({})


def test_padrao_usa_o_webbrowser_do_sistema(monkeypatch: pytest.MonkeyPatch) -> None:
    chamadas: list[str] = []
    monkeypatch.setattr(open_claude.webbrowser, "open", lambda url: chamadas.append(url) or True)

    assert abrir_claude() == MENSAGEM_ABERTA
    assert chamadas == ["https://claude.ai"]
