"""F8-T05: achar janela e elemento pela árvore simulada; clicar só no elemento pedido."""

import asyncio
from typing import Any

import pytest
from fakes_ui import FakeUi

from jarbas.tools.input import InputGuard
from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.windows_ui import (
    UiElement,
    build_ui_tools,
    find_element,
    find_window,
    search_and_list,
)

ARVORE: dict[str, list[UiElement]] = {
    "Caixa de Entrada - Outlook": [
        UiElement("Novo e-mail", "Button"),
        UiElement("Pesquisar", "Edit"),
        UiElement("Enviar", "Button"),
        UiElement("Ana Souza", "ListItem"),
        UiElement("Ana Paula", "ListItem"),
    ],
    "Calculadora": [UiElement("Somar", "Button")],
}


def _ui() -> FakeUi:
    return FakeUi({titulo: list(itens) for titulo, itens in ARVORE.items()})


def test_acha_janela_pelo_titulo_sem_acento_nem_maiuscula() -> None:
    ui = FakeUi({"Relatório Semanal - Word": []})

    assert find_window(ui, "relatorio").title == "Relatório Semanal - Word"


def test_janela_inexistente_e_recusada_com_o_titulo_procurado() -> None:
    with pytest.raises(ToolError, match="janela não encontrada: Teams"):
        find_window(_ui(), "Teams")


def test_acha_elemento_por_nome_exato_antes_de_parcial() -> None:
    ui = _ui()
    janela = find_window(ui, "Outlook")

    assert find_element(ui, janela, "enviar").name == "Enviar"
    assert find_element(ui, janela, "novo").name == "Novo e-mail"


def test_elemento_pode_ser_filtrado_pelo_papel() -> None:
    ui = _ui()
    janela = find_window(ui, "Outlook")

    assert find_element(ui, janela, "pesquisar", role="Edit").name == "Pesquisar"
    with pytest.raises(ToolError, match="elemento não encontrado"):
        find_element(ui, janela, "pesquisar", role="Button")


def test_elemento_inexistente_e_recusado_com_o_nome_procurado() -> None:
    ui = _ui()
    janela = find_window(ui, "Outlook")

    with pytest.raises(ToolError, match="elemento não encontrado: Excluir"):
        find_element(ui, janela, "Excluir")


def test_busca_digita_na_caixa_e_lista_resultados() -> None:
    ui = _ui()
    janela = find_window(ui, "Outlook")

    nomes = search_and_list(ui, janela, "Pesquisar", "ana")

    assert ui.typed == [("Pesquisar", "ana")]
    assert nomes == ["Ana Souza", "Ana Paula"]


def test_click_element_clica_so_no_elemento_pedido() -> None:
    ui = _ui()
    registry = build_ui_tools(ToolRegistry(), ui, InputGuard())
    registry.set_confirmation(_sim, timeout_seconds=5)

    resposta = asyncio.run(registry.acall("click_element", {"window": "Outlook", "name": "Enviar"}))

    assert ui.invoked == ["Enviar"]
    assert resposta == "Cliquei em Enviar."


def test_click_element_sem_elemento_nao_clica_em_nada_mais() -> None:
    ui = _ui()
    registry = build_ui_tools(ToolRegistry(), ui, InputGuard())
    registry.set_confirmation(_sim, timeout_seconds=5)

    with pytest.raises(ToolError, match="elemento não encontrado: Apagar"):
        asyncio.run(registry.acall("click_element", {"window": "Outlook", "name": "Apagar"}))
    assert ui.invoked == []


def test_click_element_pede_confirmacao() -> None:
    ui = _ui()
    registry = build_ui_tools(ToolRegistry(), ui, InputGuard())
    perguntas: list[str] = []

    async def confirma(name: str, args: dict[str, Any]) -> bool:
        perguntas.append(name)
        return False

    registry.set_confirmation(confirma, timeout_seconds=5)

    with pytest.raises(ToolError, match="recusada"):
        asyncio.run(registry.acall("click_element", {"window": "Calculadora", "name": "Somar"}))
    assert perguntas == ["click_element"]
    assert ui.invoked == []


async def _sim(name: str, args: dict[str, Any]) -> bool:
    return True
