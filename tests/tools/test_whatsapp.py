"""AC010 (e parte do WhatsApp de AC007): mensagem e chamada pela janela simulada."""

import asyncio
from typing import Any

import pytest
from fakes_ui import FakeKeys, FakeUi

from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.whatsapp import (
    CLOSED_TO_SEND,
    DRAFT_FOUND,
    NO_CALL,
    build_whatsapp_tools,
)
from jarbas.tools.windows_ui import UiElement

WHATSAPP = "WhatsApp"
COMPOSE = "Digite uma mensagem"


def _tree() -> dict[str, list[UiElement]]:
    return {
        WHATSAPP: [
            UiElement("Pesquisar", "Edit"),
            UiElement("Bia Ribeiro", "ListItem"),
            UiElement("Beto Lopes", "ListItem"),
            UiElement(COMPOSE, "Edit"),
            UiElement("Atender", "Button"),
            UiElement("Recusar", "Button"),
        ]
    }


class _Sim:
    """Confirmação de teste; guarda o que foi mostrado e quantas ações já tinham saído."""

    def __init__(self, keys: FakeKeys, aprova: bool = True) -> None:
        self.keys = keys
        self.aprova = aprova
        self.mostradas: list[dict[str, Any]] = []
        self.acoes_na_pergunta: list[int] = []

    async def __call__(self, name: str, shown: dict[str, Any]) -> bool:
        self.mostradas.append(shown)
        self.acoes_na_pergunta.append(len(self.keys.actions))
        return self.aprova


def _setup(
    tree: dict[str, list[UiElement]] | None = None,
    texts: dict[str, str] | None = None,
    aprova: bool = True,
) -> tuple[ToolRegistry, FakeUi, FakeKeys, _Sim]:
    ui = FakeUi(tree if tree is not None else _tree(), texts)
    keys = FakeKeys()
    registry = build_whatsapp_tools(ToolRegistry(), ui, keys)
    sim = _Sim(keys, aprova)
    registry.set_confirmation(sim, timeout_seconds=5)
    return registry, ui, keys, sim


def test_manda_a_mensagem_so_depois_do_sim_e_aperta_enter() -> None:
    registry, ui, keys, sim = _setup()

    resposta = asyncio.run(
        registry.acall("whatsapp_send", {"contact": "bia", "text": "chego em 10 minutos"})
    )

    assert sim.mostradas == [{"para": "Bia Ribeiro", "mensagem": "chego em 10 minutos"}]
    # Na hora da pergunta nada tinha sido digitado; depois vieram o texto e o Enter.
    assert sim.acoes_na_pergunta == [0]
    assert keys.actions == [
        ("write", "chego em 10 minutos"),
        ("hotkey", ("enter",)),
    ]
    assert ui.invoked[-1] == COMPOSE
    assert resposta == "Mensagem enviada para Bia Ribeiro."


def test_caixa_com_rascunho_para_e_avisa_sem_perguntar() -> None:
    registry, _, keys, sim = _setup(texts={COMPOSE: "rascunho meu"})

    with pytest.raises(ToolError) as erro:
        asyncio.run(registry.acall("whatsapp_send", {"contact": "Bia", "text": "oi"}))
    assert str(erro.value) == DRAFT_FOUND
    assert sim.mostradas == []
    assert keys.actions == []


def test_nome_ambiguo_nao_manda_nada() -> None:
    registry, _, keys, sim = _setup()

    with pytest.raises(ToolError, match="mais de um resultado"):
        asyncio.run(registry.acall("whatsapp_send", {"contact": "B", "text": "oi"}))
    assert keys.actions == [] and sim.mostradas == []


def test_sem_sim_nao_digita_nem_aperta_enter() -> None:
    registry, _, keys, _ = _setup(aprova=False)

    with pytest.raises(ToolError, match="recusada"):
        asyncio.run(registry.acall("whatsapp_send", {"contact": "Bia", "text": "oi"}))
    assert keys.actions == []


def test_texto_vazio_ou_longo_demais_e_recusado() -> None:
    registry, _, keys, _ = _setup()

    with pytest.raises(ToolError, match="texto da mensagem"):
        asyncio.run(registry.acall("whatsapp_send", {"contact": "Bia", "text": "  "}))
    with pytest.raises(ToolError, match="longo demais"):
        asyncio.run(registry.acall("whatsapp_send", {"contact": "Bia", "text": "a" * 2001}))
    assert keys.actions == []


def test_whatsapp_fechado_avisa_para_abrir() -> None:
    registry, _, _, _ = _setup({"Notas - Bloco de Notas": []})

    with pytest.raises(ToolError) as erro:
        asyncio.run(registry.acall("whatsapp_send", {"contact": "Bia", "text": "oi"}))
    assert str(erro.value) == CLOSED_TO_SEND


def test_atende_clicando_so_no_botao_atender() -> None:
    registry, ui, _, sim = _setup()

    resposta = asyncio.run(registry.acall("whatsapp_answer", {"accept": True}))

    assert ui.invoked == ["Atender"]
    assert sim.mostradas == [{"ação": "atender a chamada"}]
    assert resposta == "Atendi a chamada do WhatsApp."


def test_recusa_clicando_so_no_botao_recusar() -> None:
    registry, ui, _, _ = _setup()

    asyncio.run(registry.acall("whatsapp_answer", {"accept": False}))

    assert ui.invoked == ["Recusar"]


def test_sem_chamada_nao_clica_em_nada() -> None:
    tree = {WHATSAPP: [UiElement("Pesquisar", "Edit"), UiElement(COMPOSE, "Edit")]}
    registry, ui, _, _ = _setup(tree)

    with pytest.raises(ToolError) as erro:
        asyncio.run(registry.acall("whatsapp_answer", {"accept": True}))
    assert str(erro.value) == NO_CALL
    assert ui.invoked == []
