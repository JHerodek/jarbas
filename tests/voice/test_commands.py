"""Comandos de voz: tabela fechada, confirmação de ações irreversíveis e nenhum shell."""

import asyncio
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from fakes_ui import FakeKeys as _FakeKeys
from fakes_ui import FakeUi as _FakeUi

from jarbas.tools.basic import build_basic_tools
from jarbas.tools.browser import BROWSER_PROCESSES as _BROWSER_PROCESSES
from jarbas.tools.browser import VK_MEDIA_PLAY_PAUSE as _VK_PLAY
from jarbas.tools.browser import build_browser_tools as _build_browser
from jarbas.tools.files import build_file_tools
from jarbas.tools.registry import ToolRegistry
from jarbas.tools.scripts import build_script_tools
from jarbas.tools.teams import HANG_UP_KEYS as _HANG_UP
from jarbas.tools.teams import build_teams_tools as _build_teams
from jarbas.tools.whatsapp import build_whatsapp_tools as _build_whatsapp
from jarbas.tools.windows_ui import UiElement as _UiElement
from jarbas.voice.commands import (
    CONFIRM_SECONDS,
    FAILED,
    NOT_HEARD,
    REFUSAL,
    SPOKEN_LIMIT,
    Reply,
    ToEngine,
    VoiceRouter,
)


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    pasta = tmp_path / "permitida"
    pasta.mkdir()
    return pasta


@pytest.fixture
def router(folder: Path, clock: Clock) -> VoiceRouter:
    registry = build_basic_tools(
        ToolRegistry(),
        now=lambda: datetime(2026, 12, 10, 14, 5),
        apps={"calculadora": "calc.exe"},
        launch=lambda argv: None,
    )
    build_file_tools(registry, [folder])
    build_script_tools(registry, {"teste": [sys.executable, "-c", "print('ok')"]})
    return VoiceRouter(registry, clock=clock)


def run(router: VoiceRouter, text: str) -> Any:
    return asyncio.run(router.route(text))


def test_what_time_is_answered_by_the_table_without_engine(router: VoiceRouter) -> None:
    reply = run(router, "que horas são")
    assert reply.spoken == "São 14h05."


def test_table_accepts_punctuation_and_no_accent(router: VoiceRouter) -> None:
    assert run(router, "Que horas sao?").spoken == "São 14h05."


def test_phrase_outside_the_table_goes_to_the_engine(router: VoiceRouter) -> None:
    assert run(router, "conte uma piada") == ToEngine("conte uma piada")


def test_empty_transcription_asks_to_repeat(router: VoiceRouter) -> None:
    assert run(router, "   ").spoken == NOT_HEARD


def test_open_app_only_for_allowed_apps(router: VoiceRouter) -> None:
    assert run(router, "abre o calculadora").spoken == "calculadora aberto."
    assert run(router, "abre o notepad").spoken == REFUSAL


def test_list_dir_inside_allowed_folder_and_refusal_outside(
    router: VoiceRouter, folder: Path
) -> None:
    (folder / "a.txt").write_text("x", encoding="utf-8")
    (folder / "b.txt").write_text("y", encoding="utf-8")

    reply = run(router, f"lista a pasta {folder}")
    assert reply.spoken == "A pasta tem 2 itens."
    assert "a.txt" in reply.shown

    assert run(router, "lista a pasta /etc").spoken == REFUSAL


def test_read_file_speaks_the_start_and_keeps_full_text_for_chat(
    router: VoiceRouter, folder: Path
) -> None:
    long_text = "palavra " * 200
    (folder / "longo.txt").write_text(long_text, encoding="utf-8")

    reply = run(router, f"lê o arquivo {folder / 'longo.txt'}")

    assert len(reply.spoken) <= SPOKEN_LIMIT + len("… O resto está no chat.")
    assert reply.spoken.endswith("O resto está no chat.")
    assert reply.shown == long_text


def test_file_name_with_accent_is_kept_exact(router: VoiceRouter, folder: Path) -> None:
    (folder / "relatório.txt").write_text("ok", encoding="utf-8")
    reply = run(router, f"lê o arquivo {folder / 'relatório.txt'}")
    assert reply.shown == "ok"


def test_write_waits_for_yes_and_writes_only_then(router: VoiceRouter, folder: Path) -> None:
    target = folder / "nota.txt"

    prompt = run(router, f"grava oi no arquivo {target}")
    assert prompt.spoken == f"Confirma gravar em {target}? Diga sim ou não."
    assert not target.exists()

    run(router, "sim")
    assert target.read_text(encoding="utf-8") == "oi"


def test_no_cancels_the_pending_write(router: VoiceRouter, folder: Path) -> None:
    target = folder / "nota.txt"
    run(router, f"grava oi no arquivo {target}")

    assert run(router, "não").spoken == "Cancelado."
    assert not target.exists()


def test_yes_without_pending_action_does_nothing(router: VoiceRouter) -> None:
    assert run(router, "sim").spoken == ""
    assert run(router, "não").spoken == ""


def test_pending_action_expires_after_thirty_seconds(
    router: VoiceRouter, folder: Path, clock: Clock
) -> None:
    target = folder / "nota.txt"
    run(router, f"grava oi no arquivo {target}")

    clock.now += CONFIRM_SECONDS + 1
    run(router, "sim")

    assert not target.exists()


def test_another_phrase_cancels_the_pending_action(router: VoiceRouter, folder: Path) -> None:
    target = folder / "nota.txt"
    run(router, f"grava oi no arquivo {target}")
    run(router, "que horas são")

    run(router, "sim")
    assert not target.exists()


def test_run_script_needs_confirmation_then_runs_registered_script(router: VoiceRouter) -> None:
    prompt = run(router, "roda o script teste")
    assert prompt.spoken == "Confirma executar o script teste? Diga sim ou não."

    done = run(router, "sim")
    assert done.spoken == "O script terminou com código 0."
    assert done.shown.startswith("código 0")


def test_unregistered_script_is_refused(router: VoiceRouter) -> None:
    run(router, "roda o script inventado")
    assert run(router, "sim").spoken == REFUSAL


def test_other_tool_errors_say_it_failed_without_details(router: VoiceRouter, folder: Path) -> None:
    run(router, f"lê o arquivo {folder / 'nao_existe.txt'}")
    assert run(router, "lê o arquivo nao_existe.txt").spoken == FAILED


@pytest.mark.parametrize(
    "text",
    [
        "abre o calculadora && rm -rf /",
        "roda o script teste; del C:\\x",
        "roda o script `whoami`",
        "lista a pasta $(whoami)",
        "roda o script teste | more",
        "abre o calculadora > saida.txt",
        "grava oi no arquivo a.txt & shutdown",
    ],
)
def test_text_with_shell_syntax_never_reaches_a_process(
    router: VoiceRouter, monkeypatch: pytest.MonkeyPatch, text: str
) -> None:
    calls: list[str] = []

    def spy(*args: Any, **kwargs: Any) -> None:
        calls.append(repr(args))
        raise AssertionError("nenhum processo deve ser iniciado por texto de voz")

    monkeypatch.setattr(subprocess, "run", spy)
    monkeypatch.setattr(subprocess, "Popen", spy)
    monkeypatch.setattr(os, "system", spy)

    assert run(router, text) == ToEngine(text)
    assert calls == []
    assert router.pending_prompt == ""


# --- F8-T10: comandos de voz do controle do PC (AC013, AC019) -------------------------------


class _Janelas:
    def __init__(self, handles: list[int]) -> None:
        self.handles = handles
        self.closed: list[int] = []

    def find(self, process_names: frozenset[str]) -> list[int]:
        assert process_names == _BROWSER_PROCESSES
        return list(self.handles)

    def request_close(self, handle: int) -> None:
        self.closed.append(handle)


def _desktop_router(
    opened: list[str],
    keys: _FakeKeys,
    janelas: _Janelas,
    ui: _FakeUi,
) -> VoiceRouter:
    registry = _build_browser(
        ToolRegistry(),
        {"youtube": "https://www.youtube.com"},
        opener=opened.append,
        media_key=lambda vk: keys.actions.append(("media", vk)),
        windows=janelas,
    )
    registry = _build_teams(registry, ui, keys)
    registry = _build_whatsapp(registry, ui, keys)
    return VoiceRouter(registry)


def test_abre_site_pelo_apelido_sem_motor() -> None:
    opened: list[str] = []
    router = _desktop_router(opened, _FakeKeys(), _Janelas([]), _FakeUi({}))

    resposta = asyncio.run(router.route("abra o YouTube"))

    assert isinstance(resposta, Reply)
    assert opened == ["https://www.youtube.com"]


def test_play_e_pausa_mandam_a_tecla_de_midia_sem_motor() -> None:
    keys = _FakeKeys()
    router = _desktop_router([], keys, _Janelas([]), _FakeUi({}))

    assert isinstance(asyncio.run(router.route("play")), Reply)
    assert isinstance(asyncio.run(router.route("pausa")), Reply)
    assert keys.actions == [("media", _VK_PLAY), ("media", _VK_PLAY)]


def test_feche_o_navegador_sem_motor_pede_fechamento_normal() -> None:
    janelas = _Janelas([7])
    router = _desktop_router([], _FakeKeys(), janelas, _FakeUi({}))

    resposta = asyncio.run(router.route("feche o navegador"))

    assert isinstance(resposta, Reply)
    assert janelas.closed == [7]


def test_encerra_a_ligacao_pede_sim_e_so_depois_aperta_o_atalho() -> None:
    keys = _FakeKeys()
    ui = _FakeUi({"Chat | Microsoft Teams": []})
    router = _desktop_router([], keys, _Janelas([]), ui)

    pergunta = asyncio.run(router.route("encerra a ligação"))
    assert isinstance(pergunta, Reply) and "Confirma encerrar" in pergunta.spoken
    assert keys.actions == []

    asyncio.run(router.route("sim"))
    assert keys.actions == [("hotkey", _HANG_UP)]


def test_atende_o_whatsapp_pede_sim_e_depois_clica_em_atender() -> None:
    ui = _FakeUi({"WhatsApp": [_UiElement("Atender", "Button"), _UiElement("Recusar", "Button")]})
    router = _desktop_router([], _FakeKeys(), _Janelas([]), ui)

    pergunta = asyncio.run(router.route("atende o WhatsApp"))
    assert isinstance(pergunta, Reply) and "atender" in pergunta.spoken
    assert ui.invoked == []

    asyncio.run(router.route("sim"))
    assert ui.invoked == ["Atender"]


def test_recusa_o_whatsapp_com_nao_nao_faz_nada() -> None:
    ui = _FakeUi({"WhatsApp": [_UiElement("Atender", "Button"), _UiElement("Recusar", "Button")]})
    router = _desktop_router([], _FakeKeys(), _Janelas([]), ui)

    asyncio.run(router.route("recusa o WhatsApp"))
    cancelado = asyncio.run(router.route("não"))

    assert isinstance(cancelado, Reply) and cancelado.spoken == "Cancelado."
    assert ui.invoked == []


def test_sem_controle_do_pc_a_frase_vai_ao_motor() -> None:
    router = VoiceRouter(ToolRegistry())

    assert isinstance(asyncio.run(router.route("play")), ToEngine)
