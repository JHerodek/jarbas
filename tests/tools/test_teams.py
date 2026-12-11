"""AC009 (e parte do Teams de AC007): ligar e encerrar pela janela do Teams simulada."""

import asyncio
from typing import Any

import pytest
from fakes_ui import FakeUi

from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.teams import (
    AUDIO_BUTTON,
    CLOSED_TO_CALL,
    CLOSED_TO_HANG_UP,
    HANG_UP_KEYS,
    VIDEO_BUTTON,
    build_teams_tools,
)
from jarbas.tools.windows_ui import UiElement

TEAMS = "Chat | Microsoft Teams"


def _teams_tree() -> dict[str, list[UiElement]]:
    return {
        TEAMS: [
            UiElement("Pesquisar", "Edit"),
            UiElement("Carlos Lima", "ListItem"),
            UiElement("Carla Mota", "ListItem"),
            UiElement("Ana Souza", "ListItem"),
            UiElement(AUDIO_BUTTON, "Button"),
            UiElement(VIDEO_BUTTON, "Button"),
        ]
    }


class FakeKeys:
    def __init__(self) -> None:
        self.hotkeys: list[tuple[str, ...]] = []

    def hotkey(self, keys: tuple[str, ...]) -> None:
        self.hotkeys.append(keys)

    def write(self, text: str) -> None: ...

    def click(self, x: int, y: int, button: str, double: bool) -> None: ...

    def scroll(self, clicks: int) -> None: ...

    def screen_size(self) -> tuple[int, int]:
        return (1920, 1080)


class _Sim:
    def __init__(self, aprova: bool = True) -> None:
        self.aprova = aprova
        self.mostradas: list[dict[str, Any]] = []

    async def __call__(self, name: str, shown: dict[str, Any]) -> bool:
        self.mostradas.append(shown)
        return self.aprova


def _setup(
    tree: dict[str, list[UiElement]], aprova: bool = True
) -> tuple[ToolRegistry, FakeUi, FakeKeys, _Sim]:
    ui = FakeUi(tree)
    keys = FakeKeys()
    registry = build_teams_tools(ToolRegistry(), ui, keys)
    sim = _Sim(aprova)
    registry.set_confirmation(sim, timeout_seconds=5)
    return registry, ui, keys, sim


def test_liga_por_audio_para_o_nome_que_o_app_mostra() -> None:
    registry, ui, _, sim = _setup(_teams_tree())

    resposta = asyncio.run(registry.acall("teams_call", {"contact": "carlos"}))

    assert sim.mostradas == [{"para": "Carlos Lima", "ligação": "áudio"}]
    # A prévia e a ligação buscam de novo, para conferir o estado da janela antes de agir.
    assert ui.typed == [("Pesquisar", "carlos"), ("Pesquisar", "carlos")]
    assert ui.invoked == ["Carlos Lima", AUDIO_BUTTON]
    assert resposta == "Liguei para Carlos Lima."


def test_liga_por_video_quando_pedido() -> None:
    registry, ui, _, sim = _setup(_teams_tree())

    asyncio.run(registry.acall("teams_call", {"contact": "Ana", "video": True}))

    assert sim.mostradas == [{"para": "Ana Souza", "ligação": "vídeo"}]
    assert ui.invoked == ["Ana Souza", VIDEO_BUTTON]


def test_nome_ambiguo_pede_o_nome_completo_e_nao_liga() -> None:
    registry, ui, _, sim = _setup(_teams_tree())

    with pytest.raises(ToolError, match="mais de um resultado"):
        asyncio.run(registry.acall("teams_call", {"contact": "Car"}))
    assert ui.invoked == [] and sim.mostradas == []


def test_pessoa_nao_encontrada_nao_inventa() -> None:
    registry, ui, _, _ = _setup(_teams_tree())

    with pytest.raises(ToolError, match="não achei Pedro no Teams"):
        asyncio.run(registry.acall("teams_call", {"contact": "Pedro"}))
    assert ui.invoked == []


def test_sem_sim_na_tela_nao_liga() -> None:
    registry, ui, _, _ = _setup(_teams_tree(), aprova=False)

    with pytest.raises(ToolError, match="recusada"):
        asyncio.run(registry.acall("teams_call", {"contact": "Carlos"}))
    assert ui.invoked == []


def test_teams_fechado_avisa_para_abrir() -> None:
    registry, _, _, _ = _setup({"Notas - Bloco de Notas": []})

    with pytest.raises(ToolError) as erro:
        asyncio.run(registry.acall("teams_call", {"contact": "Carlos"}))
    assert str(erro.value) == CLOSED_TO_CALL


def test_botao_de_ligacao_ausente_nao_clica_em_outro_lugar() -> None:
    tree = _teams_tree()
    tree[TEAMS] = [item for item in tree[TEAMS] if item.name != AUDIO_BUTTON]
    registry, ui, _, _ = _setup(tree)

    with pytest.raises(ToolError, match="elemento não encontrado"):
        asyncio.run(registry.acall("teams_call", {"contact": "Carlos"}))
    assert ui.invoked == ["Carlos Lima"]


def test_encerrar_foca_o_teams_e_aperta_o_atalho() -> None:
    registry, ui, keys, sim = _setup(_teams_tree())

    resposta = asyncio.run(registry.acall("teams_hang_up", {}))

    assert ui.focused == [TEAMS]
    assert keys.hotkeys == [HANG_UP_KEYS]
    assert len(sim.mostradas) == 1  # pediu confirmação
    assert "encerrar" in resposta


def test_encerrar_sem_teams_avisa() -> None:
    registry, _, keys, _ = _setup({})

    with pytest.raises(ToolError) as erro:
        asyncio.run(registry.acall("teams_hang_up", {}))
    assert str(erro.value) == CLOSED_TO_HANG_UP
    assert keys.hotkeys == []


def test_encerrar_sem_confirmacao_nao_aperta_nada() -> None:
    registry, ui, keys, _ = _setup(_teams_tree(), aprova=False)

    with pytest.raises(ToolError, match="recusada"):
        asyncio.run(registry.acall("teams_hang_up", {}))
    assert keys.hotkeys == [] and ui.focused == []
