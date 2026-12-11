import asyncio

import pytest
from fakes_ui import FakeUi, elemento

from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.windows_ui import (
    build_windows_ui_tools,
    find_elements,
    find_window,
    require_one_element,
)


def _ui() -> FakeUi:
    return FakeUi(
        {
            "Caixa de Entrada - Outlook": [
                elemento(10, "Enviar"),
                elemento(11, "Pesquisar", "Edit"),
            ],
            "Configurações": [elemento(20, "Salvar")],
            "Ana Teste - Teams": [elemento(30, "Ligar"), elemento(31, "Ligar vídeo")],
        }
    )


def _confirma(valor: bool) -> ToolRegistry:
    registro = ToolRegistry()

    async def decide(_nome: str, _args: dict[str, object]) -> bool:
        return valor

    registro.set_confirmation(decide, timeout_seconds=1)
    return registro


def test_acha_janela_pelo_titulo_sem_acento_nem_caixa() -> None:
    achada = find_window(_ui(), "configuracoes")
    assert achada is not None
    assert achada.title == "Configurações"
    assert find_window(_ui(), "inexistente") is None
    assert find_window(_ui(), "   ") is None


def test_acha_elemento_por_nome_e_papel() -> None:
    elementos = _ui().elements(0)
    assert [e.handle for e in find_elements(elementos, "pesquis", "Edit")] == [11]
    assert find_elements(elementos, "pesquis", "Button") == []


def test_clique_precisa_de_confirmacao_e_nao_roda_direto() -> None:
    ui = _ui()
    registro = build_windows_ui_tools(ToolRegistry(), ui)

    with pytest.raises(ToolError, match="confirmação"):
        registro.call("click_element", {"window": "Configurações", "name": "Salvar"})
    assert ui.invocados == []


def test_clique_recusado_pelo_usuario_nao_invoca() -> None:
    ui = _ui()
    registro = build_windows_ui_tools(_confirma(False), ui)

    with pytest.raises(ToolError, match="recusada"):
        asyncio.run(registro.acall("click_element", {"window": "Configurações", "name": "Salvar"}))
    assert ui.invocados == []


def test_clique_confirmado_foca_a_janela_e_invoca_o_elemento() -> None:
    ui = _ui()
    registro = build_windows_ui_tools(_confirma(True), ui)

    resultado = asyncio.run(
        registro.acall("click_element", {"window": "Configurações", "name": "Salvar"})
    )
    assert resultado == "cliquei em Salvar"
    assert ui.focados == [1]
    assert ui.invocados == [20]


def test_janela_inexistente_diz_o_titulo_procurado() -> None:
    ui = _ui()
    registro = build_windows_ui_tools(_confirma(True), ui)

    with pytest.raises(ToolError, match="janela não encontrada: Planilha X"):
        asyncio.run(registro.acall("click_element", {"window": "Planilha X", "name": "Salvar"}))
    assert ui.invocados == []


def test_elemento_inexistente_diz_o_nome_procurado_e_nao_clica_em_outro() -> None:
    ui = _ui()
    registro = build_windows_ui_tools(_confirma(True), ui)

    with pytest.raises(ToolError, match="elemento não encontrado: Cancelar"):
        asyncio.run(
            registro.acall("click_element", {"window": "Configurações", "name": "Cancelar"})
        )
    assert ui.invocados == []


def test_nome_ambiguo_nao_escolhe_no_chute() -> None:
    elementos = _ui().elements(2)  # "Ligar" e "Ligar vídeo"
    with pytest.raises(ToolError, match="mais de um elemento"):
        require_one_element(elementos, "Ligar")
    assert require_one_element(elementos, "Ligar vídeo").handle == 31
