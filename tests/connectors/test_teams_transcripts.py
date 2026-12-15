"""Transcrições do Teams: busca, download simulado e parser de VTT. Sem rede."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from playwright.async_api import BrowserContext, Route

from alfred.browser import LoginRequiredError, PerfilNavegador
from alfred.browser.errors import PageChangedError
from alfred.connectors.teams_transcripts import (
    STATUS_BAIXADA,
    STATUS_SEM_TRANSCRICAO,
    TeamsTranscriptsConnector,
    nome_do_arquivo,
)
from alfred.text.vtt import ErroVtt, parse_vtt, texto_da_transcricao
from chromium_teste import argumentos as argumentos_chromium

CHROMIUM_CONTEINER = "/opt/pw-browsers/chromium-1243/chrome-linux64/chrome"
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
LOGIN = "https://login.microsoftonline.com/common/oauth2/authorize"
DIA = date(2026, 12, 10)


def _ler(caminho: Path) -> str:
    return caminho.read_text(encoding="utf-8")


def _perfil(pasta: Path, rotas: dict[str, tuple[str, str] | None]) -> PerfilNavegador:
    """Rotas do Teams: caminho -> (tipo, corpo); `None` simula sessão expirada."""

    async def preparar(contexto: BrowserContext) -> None:
        async def responder(rota: Route) -> None:
            caminho = rota.request.url.split("teams.microsoft.com", 1)[-1].split("?")[0]
            if caminho not in rotas:
                await rota.abort()
                return
            conteudo = rotas[caminho]
            if conteudo is None:
                await rota.fulfill(status=302, headers={"location": LOGIN})
            else:
                tipo, corpo = conteudo
                await rota.fulfill(status=200, content_type=tipo, body=corpo)

        async def login(rota: Route) -> None:
            await rota.fulfill(
                status=200, content_type="text/html; charset=utf-8", body="<form></form>"
            )

        await contexto.route("**/*", lambda rota: rota.abort())
        await contexto.route("https://teams.microsoft.com/**", responder)
        await contexto.route("https://login.microsoftonline.com/**", login)

    executavel = CHROMIUM_CONTEINER if Path(CHROMIUM_CONTEINER).exists() else None
    return PerfilNavegador(
        pasta / "browser-profile",
        executavel=executavel,
        argumentos=argumentos_chromium(executavel),
        preparar_contexto=preparar,
    )


def _rotas_padrao() -> dict[str, tuple[str, str] | None]:
    html = "text/html; charset=utf-8"
    return {
        "/v2/reunioes": (html, _ler(FIXTURES / "pages" / "teams_meetings.html")),
        "/v2/reunioes/M001/recap": (html, _ler(FIXTURES / "pages" / "teams_recap.html")),
        "/v2/transcricoes/M001.vtt": (
            "text/vtt; charset=utf-8",
            _ler(FIXTURES / "transcripts" / "sample.vtt"),
        ),
    }


# --- parser de VTT -------------------------------------------------------


def test_parse_vtt_le_orador_multilinha_e_fala_sem_orador() -> None:
    segmentos = parse_vtt(_ler(FIXTURES / "transcripts" / "sample.vtt"))
    assert [s.orador for s in segmentos] == ["Ana Exemplo", "Bruno Exemplo", None]
    assert segmentos[1].texto == "Terminei o módulo de faturamento e preciso de revisão até sexta."
    assert segmentos[0].inicio == "00:00:01.000"
    assert segmentos[0].fim == "00:00:04.200"


def test_texto_da_transcricao_uma_linha_por_fala() -> None:
    texto = texto_da_transcricao(parse_vtt(_ler(FIXTURES / "transcripts" / "sample.vtt")))
    assert texto.splitlines()[0] == "Ana Exemplo: Bom dia, vamos começar a revisão semanal."
    assert texto.splitlines()[2] == "Sem orador identificado nesta fala."


def test_vtt_sem_cabecalho_e_rejeitado() -> None:
    with pytest.raises(ErroVtt):
        parse_vtt("00:00:01.000 --> 00:00:02.000\nOi")


def test_nome_do_arquivo_nao_aceita_separador_de_pasta() -> None:
    nome = nome_do_arquivo("../../Revisão: semanal", DIA)
    assert "/" not in nome and "\\" not in nome and ".." not in nome.replace(".vtt", "")
    assert nome.endswith("_2026-12-10.vtt")


# --- conector ------------------------------------------------------------


@pytest.mark.asyncio
async def test_baixa_transcricao_e_grava_o_arquivo(tmp_path: Path) -> None:
    conector = TeamsTranscriptsConnector(
        _perfil(tmp_path, _rotas_padrao()),
        pasta_destino=tmp_path / "transcricoes",
        tempo_limite_ms=5_000,
    )
    resultado = await conector.transcricao_da_reuniao("Revisão semanal", DIA)
    assert resultado.status == STATUS_BAIXADA
    assert resultado.caminho is not None
    assert resultado.caminho.parent == tmp_path / "transcricoes"
    assert "Terminei o módulo" in resultado.caminho.read_text(encoding="utf-8")


@pytest.mark.asyncio
async def test_segunda_reuniao_de_mesmo_titulo_e_dia_com_recap_e_baixada(tmp_path: Path) -> None:
    sem_recap = (
        '<div role="listitem" data-data="2026-12-10">'
        '<span aria-label="Título">Revisão semanal</span></div>\n      '
    )
    lista = _ler(FIXTURES / "pages" / "teams_meetings.html").replace(
        '<div role="listitem" data-data="2026-12-10">',
        sem_recap + '<div role="listitem" data-data="2026-12-10">',
        1,
    )
    rotas = {**_rotas_padrao(), "/v2/reunioes": ("text/html; charset=utf-8", lista)}
    conector = TeamsTranscriptsConnector(
        _perfil(tmp_path, rotas), pasta_destino=tmp_path / "transcricoes", tempo_limite_ms=5_000
    )

    resultado = await conector.transcricao_da_reuniao("Revisão semanal", DIA)

    assert resultado.status == STATUS_BAIXADA


@pytest.mark.asyncio
async def test_reuniao_sem_recap_e_sem_transcricao_sem_erro(tmp_path: Path) -> None:
    conector = TeamsTranscriptsConnector(
        _perfil(tmp_path, _rotas_padrao()),
        pasta_destino=tmp_path / "transcricoes",
        tempo_limite_ms=5_000,
    )
    resultado = await conector.transcricao_da_reuniao(
        "Alinhamento sem gravação", date(2026, 12, 11)
    )
    assert resultado.status == STATUS_SEM_TRANSCRICAO
    assert resultado.caminho is None


@pytest.mark.asyncio
async def test_reuniao_que_nao_esta_na_lista_e_sem_transcricao(tmp_path: Path) -> None:
    conector = TeamsTranscriptsConnector(
        _perfil(tmp_path, _rotas_padrao()),
        pasta_destino=tmp_path / "transcricoes",
        tempo_limite_ms=5_000,
    )
    resultado = await conector.transcricao_da_reuniao("Outra reunião", DIA)
    assert resultado.status == STATUS_SEM_TRANSCRICAO


@pytest.mark.asyncio
async def test_recap_sem_link_vtt_e_sem_transcricao(tmp_path: Path) -> None:
    rotas = _rotas_padrao()
    rotas["/v2/reunioes/M001/recap"] = (
        "text/html; charset=utf-8",
        "<html><body><p>Sem transcrição nesta reunião.</p></body></html>",
    )
    conector = TeamsTranscriptsConnector(
        _perfil(tmp_path, rotas), pasta_destino=tmp_path / "t", tempo_limite_ms=5_000
    )
    resultado = await conector.transcricao_da_reuniao("Revisão semanal", DIA)
    assert resultado.status == STATUS_SEM_TRANSCRICAO


@pytest.mark.asyncio
async def test_sessao_expirada_pede_login(tmp_path: Path) -> None:
    rotas = _rotas_padrao()
    rotas["/v2/reunioes"] = None
    conector = TeamsTranscriptsConnector(
        _perfil(tmp_path, rotas), pasta_destino=tmp_path / "t", tempo_limite_ms=5_000
    )
    with pytest.raises(LoginRequiredError):
        await conector.transcricao_da_reuniao("Revisão semanal", DIA)


@pytest.mark.asyncio
async def test_lista_ausente_vira_page_changed(tmp_path: Path) -> None:
    rotas = _rotas_padrao()
    rotas["/v2/reunioes"] = ("text/html; charset=utf-8", "<html><body>vazio</body></html>")
    conector = TeamsTranscriptsConnector(
        _perfil(tmp_path, rotas), pasta_destino=tmp_path / "t", tempo_limite_ms=1_500
    )
    with pytest.raises(PageChangedError):
        await conector.transcricao_da_reuniao("Revisão semanal", DIA)
