"""Comandos de voz: tabela fechada, confirmação de ações irreversíveis e nenhum shell."""

import asyncio
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from jarbas.tools.basic import build_basic_tools
from jarbas.tools.files import build_file_tools
from jarbas.tools.registry import ToolRegistry
from jarbas.tools.scripts import build_script_tools
from jarbas.voice.commands import (
    CONFIRM_SECONDS,
    FAILED,
    NOT_HEARD,
    REFUSAL,
    SPOKEN_LIMIT,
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


# ---- Controle do PC (F8): comandos de voz sem motor (AC013, AC019) ----

from jarbas.tools.browser import build_browser_tools  # noqa: E402
from jarbas.tools.input import build_input_tools  # noqa: E402
from jarbas.tools.teams import build_teams_tools  # noqa: E402
from jarbas.tools.whatsapp import build_whatsapp_tools  # noqa: E402
from jarbas.tools.windows_ui import UiElement, WindowInfo  # noqa: E402

SITES = {"youtube": "https://www.youtube.com"}


class _Abridor:
    def __init__(self) -> None:
        self.abertos: list[str] = []

    def __call__(self, alvo: str) -> None:
        self.abertos.append(alvo)


class _Midia:
    def __init__(self) -> None:
        self.apertos = 0

    def __call__(self) -> None:
        self.apertos += 1


class _Navegador:
    def __init__(self) -> None:
        self.fechadas: list[int] = []

    def windows_of_default_browser(self) -> list[int]:
        return [7]

    def request_close(self, handle: int) -> None:
        self.fechadas.append(handle)


class _Teclado:
    def __init__(self) -> None:
        self.teclas: list[tuple[str, ...]] = []

    def screen_size(self) -> tuple[int, int]:
        return 100, 100

    def write(self, text: str) -> None:
        pass

    def press(self, keys: list[str]) -> None:
        self.teclas.append(tuple(keys))

    def click(self, x: int, y: int, button: str, double: bool) -> None:
        pass

    def scroll(self, clicks: int) -> None:
        pass


class _Janelas:
    """Teams e WhatsApp abertos, com botões de chamada."""

    def __init__(self) -> None:
        self.invocados: list[int] = []
        self._arvore = {
            0: [
                UiElement(handle=20, name="Atender", role="Button"),
                UiElement(handle=21, name="Recusar", role="Button"),
            ],
            1: [],
        }

    def windows(self) -> list[WindowInfo]:
        return [WindowInfo(0, "WhatsApp"), WindowInfo(1, "Chat | Teams")]

    def focus_window(self, handle: int) -> None:
        pass

    def elements(self, window: int) -> list[UiElement]:
        return list(self._arvore[window])

    def focus_element(self, handle: int) -> None:
        pass

    def invoke_element(self, handle: int) -> None:
        self.invocados.append(handle)

    def pause(self, seconds: float) -> None:
        pass


def _desktop_router(clock: Clock, aprova: bool) -> tuple[VoiceRouter, dict[str, Any]]:
    registry = ToolRegistry()
    abridor, midia, navegador, teclado, janelas = (
        _Abridor(),
        _Midia(),
        _Navegador(),
        _Teclado(),
        _Janelas(),
    )
    build_browser_tools(registry, SITES, opener=abridor, media_key=midia, browser=navegador)
    control = build_input_tools(registry, backend=teclado)
    build_teams_tools(registry, janelas, control)
    build_whatsapp_tools(registry, janelas, control)
    pedidos: list[str] = []

    async def confirma(nome: str, _args: dict[str, Any]) -> bool:
        pedidos.append(nome)
        return aprova

    registry.set_confirmation(confirma, timeout_seconds=1)
    return (
        VoiceRouter(registry, clock=clock),
        {
            "abridor": abridor,
            "midia": midia,
            "navegador": navegador,
            "teclado": teclado,
            "janelas": janelas,
            "pedidos": pedidos,
        },
    )


def _falar(router: VoiceRouter, frase: str) -> Any:
    return asyncio.run(router.route(frase))


def test_comandos_de_site_midia_e_navegador_sem_motor(clock: Clock) -> None:
    router, rec = _desktop_router(clock, aprova=True)

    assert _falar(router, "abra o youtube").spoken  # type: ignore[union-attr]
    assert rec["abridor"].abertos == ["https://www.youtube.com"]
    _falar(router, "play")
    _falar(router, "pausa")
    assert rec["midia"].apertos == 2
    _falar(router, "feche o navegador")
    assert rec["navegador"].fechadas == [7]
    assert rec["pedidos"] == []  # nenhum desses pede confirmação


def test_encerrar_ligacao_pede_confirmacao_na_tela(clock: Clock) -> None:
    router, rec = _desktop_router(clock, aprova=True)

    _falar(router, "encerra a ligação")
    assert rec["pedidos"] == ["teams_hang_up"]
    assert rec["teclado"].teclas == [("ctrl", "shift", "h")]


def test_encerrar_ligacao_recusada_na_tela_cancela(clock: Clock) -> None:
    router, rec = _desktop_router(clock, aprova=False)

    resposta = _falar(router, "encerra a ligação")
    assert resposta.spoken == "Cancelado."  # type: ignore[union-attr]
    assert rec["teclado"].teclas == []


def test_atender_e_recusar_whatsapp_pedem_confirmacao(clock: Clock) -> None:
    router, rec = _desktop_router(clock, aprova=True)

    _falar(router, "atende o WhatsApp")
    _falar(router, "recusa o WhatsApp")
    assert rec["pedidos"] == ["whatsapp_answer", "whatsapp_answer"]
    assert rec["janelas"].invocados == [20, 21]


def test_sem_controle_do_pc_essas_frases_vao_ao_motor(clock: Clock) -> None:
    router = VoiceRouter(
        build_basic_tools(ToolRegistry(), now=lambda: datetime(2026, 1, 1)), clock=clock
    )
    assert isinstance(_falar(router, "play"), ToEngine)
    assert isinstance(_falar(router, "abra o youtube"), ToEngine)
