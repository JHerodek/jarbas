"""AC011: procurar termo no Word, Excel ou PowerPoint online aberto no navegador."""

import asyncio

import pytest
from fakes_ui import FakeUi

from jarbas.tools.input import EmergencyStop, InputGuard
from jarbas.tools.office_online import NOT_FOUND_MESSAGE, build_office_tools, is_office_online_title
from jarbas.tools.registry import ToolError, ToolRegistry


class FakeKeys:
    """Teclado simulado: registra atalhos e texto digitados."""

    def __init__(self) -> None:
        self.actions: list[tuple[str, object]] = []

    def write(self, text: str) -> None:
        self.actions.append(("write", text))

    def hotkey(self, keys: tuple[str, ...]) -> None:
        self.actions.append(("hotkey", keys))

    def click(self, x: int, y: int, button: str, double: bool) -> None:
        self.actions.append(("click", (x, y)))

    def scroll(self, clicks: int) -> None:
        self.actions.append(("scroll", clicks))

    def screen_size(self) -> tuple[int, int]:
        return (1920, 1080)


def _ui(*titulos: str) -> FakeUi:
    return FakeUi({titulo: [] for titulo in titulos})


@pytest.mark.parametrize(
    ("titulo", "esperado"),
    [
        ("Orçamento 2026 - Excel - Microsoft Edge", True),
        ("Ata da reunião - Word - Google Chrome", True),
        ("Apresentação - PowerPoint - Microsoft Edge", True),
        ("Orçamento 2026 - Excel - Microsoft Word", False),  # não é navegador
        ("Notas - Bloco de Notas", False),
        ("Wordle - Google Chrome", False),  # 'Word' dentro de outra palavra
    ],
)
def test_reconhece_titulo_de_office_online(titulo: str, esperado: bool) -> None:
    assert is_office_online_title(titulo) is esperado


def test_procura_o_termo_no_documento_aberto_no_navegador() -> None:
    ui = _ui("Notas - Bloco de Notas", "Ata da reunião - Word - Microsoft Edge")
    keys = FakeKeys()
    registry = build_office_tools(ToolRegistry(), ui, keys, InputGuard())

    resposta = registry.call("office_online_find", {"term": "prazo"})

    assert ui.focused == ["Ata da reunião - Word - Microsoft Edge"]
    assert keys.actions == [("hotkey", ("ctrl", "f")), ("write", "prazo")]
    assert "termo" in resposta


def test_sem_documento_office_no_navegador_devolve_a_mensagem_definida() -> None:
    ui = _ui("Notas - Bloco de Notas")
    keys = FakeKeys()
    registry = build_office_tools(ToolRegistry(), ui, keys, InputGuard())

    with pytest.raises(ToolError) as erro:
        registry.call("office_online_find", {"term": "prazo"})
    assert str(erro.value) == NOT_FOUND_MESSAGE
    assert keys.actions == []
    assert ui.focused == []


def test_termo_vazio_e_recusado() -> None:
    registry = build_office_tools(ToolRegistry(), _ui(), FakeKeys(), InputGuard())

    with pytest.raises(ToolError, match="termo"):
        registry.call("office_online_find", {"term": "   "})


def test_parada_de_emergencia_no_meio_da_busca_interrompe_a_digitacao() -> None:
    class Canto(FakeKeys):
        def hotkey(self, keys: tuple[str, ...]) -> None:
            raise EmergencyStop

    ui = _ui("Planilha - Excel - Google Chrome")
    keys = Canto()
    guard = InputGuard()
    registry = build_office_tools(ToolRegistry(), ui, keys, guard)

    with pytest.raises(ToolError, match="interrompidas"):
        registry.call("office_online_find", {"term": "x"})
    assert guard.stopped is True
    assert keys.actions == []


def test_office_online_nao_pede_confirmacao_e_usa_o_mesmo_teclado_do_registro() -> None:
    # Ferramenta de tabela "Não confirma": roda direto pelo registro dos motores.
    keys = FakeKeys()
    ui = _ui("Planilha - Excel - Google Chrome")
    registry = build_office_tools(ToolRegistry(), ui, keys, InputGuard())
    asyncio.run(registry.acall("office_online_find", {"term": "total"}))

    assert ("write", "total") in keys.actions
