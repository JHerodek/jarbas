"""Testes do perfil do navegador. Nenhuma chamada vai à rede: as páginas são interceptadas.

O Chromium vem do Playwright; no contêiner ele fica em `/opt/pw-browsers`. Use
`ALFRED_TEST_CHROMIUM` para apontar outro executável.
"""

from __future__ import annotations

import asyncio
import os
import time
from pathlib import Path

import pytest
from playwright.async_api import BrowserContext, Route

from alfred.browser import ErroNavegador, LoginRequiredError, PerfilNavegador, url_de_login
from alfred.browser.profile import PreparaContexto
from chromium_teste import argumentos

CHROMIUM_CONTEINER = "/opt/pw-browsers/chromium-1243/chrome-linux64/chrome"
URL_CAIXA = "https://outlook.office.com/mail/"
URL_LOGIN = "https://login.microsoftonline.com/common/oauth2/authorize"

PAGINA_CAIXA = "<html><body><h1>Caixa de entrada</h1></body></html>"
PAGINA_LOGIN = "<html><body><form><input type='password'></form></body></html>"


def _executavel() -> str | None:
    if os.environ.get("ALFRED_TEST_CHROMIUM"):
        return os.environ["ALFRED_TEST_CHROMIUM"]
    return CHROMIUM_CONTEINER if Path(CHROMIUM_CONTEINER).exists() else None


def _argumentos() -> tuple[str, ...]:
    # Contêiner Linux roda como root: o Chromium exige --no-sandbox.
    return argumentos(_executavel() if _executavel() == CHROMIUM_CONTEINER else None)


def _perfil(pasta: Path, preparar: PreparaContexto | None = None) -> PerfilNavegador:
    return PerfilNavegador(
        pasta / "browser-profile",
        executavel=_executavel(),
        argumentos=_argumentos(),
        preparar_contexto=preparar,
    )


async def _simular_outlook(contexto: BrowserContext, *, logado: bool) -> None:
    async def responder(rota: Route) -> None:
        if logado:
            await rota.fulfill(status=200, content_type="text/html", body=PAGINA_CAIXA)
        else:
            await rota.fulfill(status=302, headers={"location": URL_LOGIN})

    async def responder_login(rota: Route) -> None:
        await rota.fulfill(status=200, content_type="text/html", body=PAGINA_LOGIN)

    # Registrado primeiro: o Playwright testa as rotas da última para a primeira.
    await contexto.route("**/*", lambda rota: rota.abort())
    await contexto.route("https://outlook.office.com/**", responder)
    await contexto.route("https://login.microsoftonline.com/**", responder_login)


def test_url_de_login_reconhece_host_da_microsoft() -> None:
    assert url_de_login(URL_LOGIN)
    assert url_de_login("https://LOGIN.live.com/x")
    assert not url_de_login(URL_CAIXA)
    assert not url_de_login("https://login.microsoftonline.com.evil.test/")
    assert url_de_login("http://localhost:8000/entrar", ("localhost",))


@pytest.mark.asyncio
async def test_pagina_logada_entrega_pagina_quando_a_sessao_vale(tmp_path: Path) -> None:
    async def preparar(contexto: BrowserContext) -> None:
        await _simular_outlook(contexto, logado=True)

    perfil = _perfil(tmp_path, preparar)
    async with perfil.pagina_logada(URL_CAIXA) as pagina:
        assert await pagina.locator("h1").inner_text() == "Caixa de entrada"


@pytest.mark.asyncio
async def test_pagina_logada_pede_login_quando_a_sessao_expirou(tmp_path: Path) -> None:
    async def preparar(contexto: BrowserContext) -> None:
        await _simular_outlook(contexto, logado=False)

    perfil = _perfil(tmp_path, preparar)
    with pytest.raises(LoginRequiredError, match="Entre de novo"):
        async with perfil.pagina_logada(URL_CAIXA):
            pass


@pytest.mark.asyncio
async def test_perfil_persiste_entre_aberturas(tmp_path: Path) -> None:
    async def preparar(contexto: BrowserContext) -> None:
        await contexto.route("**/*", lambda rota: rota.abort())
        await contexto.route(
            "https://alfred.test/**",
            lambda rota: rota.fulfill(status=200, content_type="text/html", body="<html></html>"),
        )

    perfil = _perfil(tmp_path, preparar)
    async with perfil.abrir() as contexto:
        pagina = await contexto.new_page()
        await pagina.goto("https://alfred.test/")
        await pagina.evaluate("localStorage.setItem('sessao', 'ok')")

    async with perfil.abrir() as contexto:
        pagina = await contexto.new_page()
        await pagina.goto("https://alfred.test/")
        assert await pagina.evaluate("localStorage.getItem('sessao')") == "ok"


@pytest.mark.asyncio
async def test_login_assistido_termina_quando_a_pagina_sai_do_login(tmp_path: Path) -> None:
    # Primeira página: a tela de login. O "usuário" entra e a caixa abre.
    async def preparar(contexto: BrowserContext) -> None:
        await _simular_outlook(contexto, logado=True)

    perfil = _perfil(tmp_path, preparar)
    # Sessão que já valia: sem passar pelo login, a página só conta depois de ficar estável.
    await perfil.login_assistido(
        URL_CAIXA, tempo_limite_ms=5_000, visivel=False, estabilidade_sem_login_s=1.0
    )


@pytest.mark.asyncio
async def test_login_assistido_expira_sem_travar(tmp_path: Path) -> None:
    async def preparar(contexto: BrowserContext) -> None:
        await _simular_outlook(contexto, logado=False)

    perfil = _perfil(tmp_path, preparar)
    with pytest.raises(LoginRequiredError, match="tempo para entrar"):
        await perfil.login_assistido(URL_CAIXA, tempo_limite_ms=1_000, visivel=False)


def test_erro_do_navegador_e_base_comum() -> None:
    assert issubclass(LoginRequiredError, ErroNavegador)


@pytest.mark.asyncio
async def test_duas_aberturas_ao_mesmo_tempo_esperam_a_vez(tmp_path: Path) -> None:
    """O Chromium não aceita dois processos no mesmo perfil: a segunda abertura espera."""
    perfil = _perfil(tmp_path)
    dentro = 0
    maximo = 0

    async def usar() -> None:
        nonlocal dentro, maximo
        async with perfil.abrir():
            dentro += 1
            maximo = max(maximo, dentro)
            await asyncio.sleep(0.3)
            dentro -= 1

    await asyncio.gather(usar(), usar())

    assert maximo == 1


@pytest.mark.asyncio
async def test_navegacao_recusada_vira_erro_do_navegador(tmp_path: Path) -> None:
    async def preparar(contexto: BrowserContext) -> None:
        await contexto.route("**/*", lambda rota: rota.abort("internetdisconnected"))

    perfil = _perfil(tmp_path, preparar)
    with pytest.raises(ErroNavegador, match="Confira a internet"):
        async with perfil.pagina_logada(URL_CAIXA):
            pass


@pytest.mark.asyncio
async def test_perfil_ocupado_vira_erro_em_vez_de_esperar_para_sempre(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from alfred.browser import profile as modulo_perfil

    monkeypatch.setattr(modulo_perfil, "TEMPO_ESPERA_PERFIL_SEGUNDOS", 0.2)
    perfil = _perfil(tmp_path)
    trava = modulo_perfil._trava_do_perfil(perfil.pasta)
    trava.acquire()  # outra tarefa segura o perfil e não solta
    try:
        with pytest.raises(ErroNavegador, match="ocupado com outra tarefa"):
            async with perfil.abrir():
                pass
    finally:
        trava.release()


@pytest.mark.asyncio
async def test_driver_que_nao_responde_vira_erro_com_prazo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from alfred.browser import profile as modulo_perfil

    class DriverTravado:
        async def __aenter__(self) -> None:
            await asyncio.sleep(60)

        async def __aexit__(self, *args: object) -> None:
            return None

    monkeypatch.setattr(modulo_perfil, "TEMPO_PARTIDA_DO_DRIVER_SEGUNDOS", 0.2)
    monkeypatch.setattr(modulo_perfil, "async_playwright", lambda: DriverTravado())

    with pytest.raises(ErroNavegador, match="não respondeu a tempo"):
        async with _perfil(tmp_path).abrir():
            pass


URL_APP_NOVO = "https://outlook.cloud.microsoft/mail"


async def _simular_app_que_manda_para_o_login(
    contexto: BrowserContext, *, usuario_entra: bool
) -> None:
    """O app abre e, logo depois, a própria página manda para o login (como a Microsoft faz)."""

    async def app(rota: Route) -> None:
        if "entrou=1" in rota.request.url:
            corpo = "<h1>Caixa</h1>"
        else:
            corpo = "<script>setTimeout(()=>{location.href='https://login.microsoftonline.com/x'},600)</script>"
        await rota.fulfill(status=200, content_type="text/html", body=corpo)

    async def login(rota: Route) -> None:
        volta = "location.href='https://outlook.cloud.microsoft/mail?entrou=1'"
        corpo = (
            f"<script>setTimeout(()=>{{{volta}}},1500)</script>"
            if usuario_entra
            else "<h1>Digite a senha</h1>"
        )
        await rota.fulfill(status=200, content_type="text/html", body=corpo)

    await contexto.route("**/*", lambda rota: rota.abort())
    await contexto.route("https://outlook.cloud.microsoft/**", app)
    await contexto.route("https://login.microsoftonline.com/**", login)


@pytest.mark.asyncio
async def test_login_nao_termina_so_porque_o_app_abriu_antes_do_redirect_ao_login(
    tmp_path: Path,
) -> None:
    """O usuário ainda não digitou nada: o navegador não pode fechar (era o bug dos 5 segundos)."""

    async def preparar(contexto: BrowserContext) -> None:
        await _simular_app_que_manda_para_o_login(contexto, usuario_entra=False)

    perfil = _perfil(tmp_path, preparar)
    with pytest.raises(LoginRequiredError, match="tempo para entrar"):
        await perfil.login_assistido(
            URL_APP_NOVO,
            tempo_limite_ms=4_000,
            visivel=False,
            estabilidade_sem_login_s=2.0,
            estabilidade_apos_login_s=1.0,
        )


@pytest.mark.asyncio
async def test_login_termina_depois_que_o_usuario_entra_e_o_app_fica_aberto(tmp_path: Path) -> None:
    async def preparar(contexto: BrowserContext) -> None:
        await _simular_app_que_manda_para_o_login(contexto, usuario_entra=True)

    perfil = _perfil(tmp_path, preparar)
    inicio = time.monotonic()
    await perfil.login_assistido(
        URL_APP_NOVO,
        tempo_limite_ms=15_000,
        visivel=False,
        estabilidade_sem_login_s=5.0,
        estabilidade_apos_login_s=1.0,
    )

    # Passou pelo login (0,6 s) e pela volta (1,5 s) e ainda esperou o app ficar estável.
    assert time.monotonic() - inicio > 2.5
