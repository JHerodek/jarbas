"""Testes das rotas de configurações (F6-T04). Banco temporário; login M365 falso."""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from alfred import configuracoes
from alfred.browser.errors import ErroNavegador, LoginRequiredError
from alfred.configuracoes import (
    MENSAGEM_CHAVE_APLICADA,
    MENSAGEM_CHAVE_NAO_TESTADA,
    MENSAGEM_REINICIAR,
    ErroConfiguracao,
    LoginM365,
    gravar_chave_gemini,
    ler_configuracoes,
    mascarar_chave,
    registrar_rotas,
    validar_chave,
)
from alfred.storage.db import abrir, caminho_banco
from alfred.storage.migrate import migrar

CHAVE = "AIzaSyD-chave-de-teste-1234567890"
ORIGEM = "http://127.0.0.1:8765"
ORIGENS = frozenset({ORIGEM})


@pytest.fixture
def pasta(tmp_path: Path) -> Path:
    conexao = abrir(caminho_banco(tmp_path))
    migrar(conexao)
    conexao.close()
    return tmp_path


class PerfilFalso:
    """Substitui o PerfilNavegador: não abre Chromium."""

    def __init__(self, comportamento: str = "ok") -> None:
        self.comportamento = comportamento
        self.chamadas: list[str] = []

    async def login_assistido(self, url: str, **_: Any) -> None:
        self.chamadas.append(url)
        if self.comportamento == "expirou":
            raise LoginRequiredError("O tempo para entrar na conta acabou. Tente o login de novo.")
        if self.comportamento == "fechou":
            raise ErroNavegador("A janela de login foi fechada antes de terminar.")
        if self.comportamento == "inesperado":
            raise RuntimeError("detalhe interno que não deve aparecer")


def _cliente(
    pasta: Path,
    *,
    ambiente: dict[str, str] | None = None,
    perfil: PerfilFalso | None = None,
) -> Iterator[TestClient]:
    app = FastAPI()
    login = LoginM365(perfil or PerfilFalso())  # type: ignore[arg-type]

    def abrir_banco() -> sqlite3.Connection:
        conexao = abrir(caminho_banco(pasta))
        migrar(conexao)
        return conexao

    registrar_rotas(
        app,
        abrir_banco=abrir_banco,
        login_m365=login,
        origens=ORIGENS,
        ambiente=ambiente or {},
        testar_chave=lambda _chave: True,
    )
    yield TestClient(app)


@pytest.fixture
def cliente(pasta: Path) -> Iterator[TestClient]:
    yield from _cliente(pasta)


def test_mascara_mostra_so_os_ultimos_quatro_caracteres() -> None:
    assert mascarar_chave(CHAVE) == "••••7890"
    assert CHAVE not in (mascarar_chave(CHAVE) or "")
    assert mascarar_chave(None) is None
    assert mascarar_chave("") is None


def test_chave_gemini_gravada_nunca_volta_inteira(cliente: TestClient) -> None:
    resposta = cliente.put("/alfred/configuracoes/chave-gemini", json={"valor": CHAVE})
    assert resposta.status_code == 200
    assert resposta.json() == {"mensagem": "Reinicie o Alfred para usar a nova chave."}

    dados = cliente.get("/alfred/configuracoes").json()

    assert dados["chave_gemini"] == {
        "mascarada": "••••7890",
        "vem_do_ambiente": False,
        "guardada": True,
    }
    assert CHAVE not in cliente.get("/alfred/configuracoes").text


def test_chave_recusada_com_mensagem_em_portugues(cliente: TestClient) -> None:
    curta = cliente.put("/alfred/configuracoes/chave-gemini", json={"valor": "curta"})
    assert curta.status_code == 422
    assert "tamanho esperado" in curta.json()["detail"]

    com_espaco = cliente.put(
        "/alfred/configuracoes/chave-gemini", json={"valor": "AIza com espaco no meio 123"}
    )
    assert com_espaco.status_code == 422
    assert "espaços" in com_espaco.json()["detail"]


def test_validar_chave_remove_espaco_das_pontas() -> None:
    assert validar_chave(f"  {CHAVE}  ") == CHAVE


def test_chave_do_ambiente_tem_prioridade_e_avisa(pasta: Path) -> None:
    for cliente in _cliente(pasta, ambiente={"GEMINI_API_KEY": "AIzaAmbiente-0000000000000"}):
        cliente.put("/alfred/configuracoes/chave-gemini", json={"valor": CHAVE})
        dados = cliente.get("/alfred/configuracoes").json()

    assert dados["chave_gemini"]["vem_do_ambiente"] is True
    assert dados["chave_gemini"]["mascarada"] == "••••0000"


def test_motor_so_aceita_valores_da_lista(cliente: TestClient) -> None:
    ok = cliente.put("/alfred/configuracoes/motor", json={"motor": "foundry"})
    assert ok.status_code == 200
    assert cliente.get("/alfred/configuracoes").json()["motor_ativo"] == "foundry"

    ruim = cliente.put("/alfred/configuracoes/motor", json={"motor": "shell rm -rf"})
    assert ruim.status_code == 422


def test_pasta_onedrive_precisa_existir_e_ser_absoluta(cliente: TestClient, tmp_path: Path) -> None:
    ok = cliente.put("/alfred/configuracoes/pasta-onedrive", json={"caminho": str(tmp_path)})
    assert ok.status_code == 200
    assert cliente.get("/alfred/configuracoes").json()["pasta_onedrive"] == str(tmp_path)

    relativa = cliente.put("/alfred/configuracoes/pasta-onedrive", json={"caminho": "docs"})
    assert relativa.status_code == 422

    inexistente = cliente.put(
        "/alfred/configuracoes/pasta-onedrive", json={"caminho": str(tmp_path / "nao-existe")}
    )
    assert inexistente.status_code == 422


def test_integracoes_ligam_e_desligam_e_so_nomes_conhecidos(cliente: TestClient) -> None:
    cliente.put("/alfred/configuracoes/integracoes/outlook_web", json={"ligada": True})
    dados = cliente.get("/alfred/configuracoes").json()
    assert dados["integracoes"]["outlook_web"] is True
    assert dados["integracoes"]["teams_web"] is False

    cliente.put("/alfred/configuracoes/integracoes/outlook_web", json={"ligada": False})
    assert cliente.get("/alfred/configuracoes").json()["integracoes"]["outlook_web"] is False

    desconhecida = cliente.put("/alfred/configuracoes/integracoes/xpto", json={"ligada": True})
    assert desconhecida.status_code == 422


def test_login_m365_roda_em_segundo_plano_e_conecta(pasta: Path) -> None:
    perfil = PerfilFalso("ok")
    for cliente in _cliente(pasta, perfil=perfil):
        inicio = cliente.post("/alfred/configuracoes/microsoft-365/entrar")
        assert inicio.status_code == 200
        estado = _esperar(cliente, {"conectado", "erro"})

    assert estado["estado"] == "conectado"
    assert perfil.chamadas == ["https://outlook.office.com/mail/"]


def test_login_m365_mostra_erro_quando_o_tempo_acaba(pasta: Path) -> None:
    for cliente in _cliente(pasta, perfil=PerfilFalso("expirou")):
        cliente.post("/alfred/configuracoes/microsoft-365/entrar")
        estado = _esperar(cliente, {"conectado", "erro"})

    assert estado["estado"] == "erro"
    assert "tempo" in estado["mensagem"]


def test_login_m365_janela_fechada_vira_erro_claro(pasta: Path) -> None:
    for cliente in _cliente(pasta, perfil=PerfilFalso("fechou")):
        cliente.post("/alfred/configuracoes/microsoft-365/entrar")
        estado = _esperar(cliente, {"conectado", "erro"})

    assert estado["estado"] == "erro"
    assert "fechada" in estado["mensagem"]


def test_login_com_excecao_inesperada_vira_erro(pasta: Path) -> None:
    for cliente in _cliente(pasta, perfil=PerfilFalso("inesperado")):
        cliente.post("/alfred/configuracoes/microsoft-365/entrar")
        estado = _esperar(cliente, {"conectado", "erro"})

    assert estado["estado"] == "erro"
    assert "detalhe interno" not in estado["mensagem"]


def test_ler_configuracoes_com_banco_vazio_tem_padroes(pasta: Path) -> None:
    conexao = abrir(caminho_banco(pasta))
    migrar(conexao)
    dados = ler_configuracoes(conexao, {})
    conexao.close()

    assert dados["motor_ativo"] == "gemini"
    assert dados["chave_gemini"]["mascarada"] is None
    assert dados["pasta_onedrive"] is None
    assert set(dados["integracoes"].values()) == {False}


def _esperar(cliente: TestClient, alvos: set[str]) -> dict[str, str]:
    """Consulta o estado do login até sair de 'aguardando' (a thread é rápida)."""
    fim = time.monotonic() + 5
    while True:
        estado = cliente.get("/alfred/configuracoes/microsoft-365").json()
        if estado["estado"] in alvos or time.monotonic() > fim:
            return estado
        time.sleep(0.01)


def test_todas_as_rotas_recusam_pedido_de_outra_pagina(cliente: TestClient) -> None:
    de_fora = {"Origin": "https://site-mal-intencionado.example"}
    chamadas = [
        ("get", "/alfred/configuracoes", None),
        ("put", "/alfred/configuracoes/chave-gemini", {"valor": CHAVE}),
        ("put", "/alfred/configuracoes/motor", {"motor": "foundry"}),
        ("put", "/alfred/configuracoes/pasta-onedrive", {"caminho": "C:/"}),
        ("put", "/alfred/configuracoes/integracoes/outlook_web", {"ligada": True}),
        ("get", "/alfred/configuracoes/microsoft-365", None),
        ("post", "/alfred/configuracoes/microsoft-365/entrar", None),
    ]
    for metodo, caminho, corpo in chamadas:
        resposta = getattr(cliente, metodo)(
            caminho, headers=de_fora, **({"json": corpo} if corpo else {})
        )
        assert resposta.status_code == 403, (metodo, caminho)


def test_a_propria_interface_continua_passando(cliente: TestClient) -> None:
    assert cliente.get("/alfred/configuracoes", headers={"Origin": ORIGEM}).status_code == 200


def _cliente_http(status: int | None) -> httpx.Client:
    """Cliente HTTP falso: devolve o status dado, ou erro de rede quando for None."""

    def tratar(requisicao: httpx.Request) -> httpx.Response:
        assert requisicao.headers["x-goog-api-key"] == CHAVE
        if status is None:
            raise httpx.ConnectError("sem rede", request=requisicao)
        return httpx.Response(status, json={})

    return httpx.Client(transport=httpx.MockTransport(tratar))


def _testador(status: int | None) -> Callable[[str], bool]:
    return lambda chave: configuracoes.testar_chave_gemini(chave, cliente=_cliente_http(status))


@pytest.mark.parametrize("status", [400, 401, 403])
def test_chave_recusada_pelo_google_nao_e_gravada(pasta: Path, status: int) -> None:
    conexao = abrir(caminho_banco(pasta))
    migrar(conexao)

    with pytest.raises(ErroConfiguracao, match="Google recusou"):
        gravar_chave_gemini(
            conexao,
            CHAVE,
            _testador(status),
        )

    assert conexao.execute("SELECT COUNT(*) FROM settings").fetchone()[0] == 0


def test_chave_aceita_pelo_google_e_cota_esgotada_valem() -> None:
    assert configuracoes.testar_chave_gemini(CHAVE, cliente=_cliente_http(200)) is True
    assert configuracoes.testar_chave_gemini(CHAVE, cliente=_cliente_http(429)) is True


def test_sem_rede_a_chave_e_gravada_com_aviso(pasta: Path) -> None:
    conexao = abrir(caminho_banco(pasta))
    migrar(conexao)

    mensagem = gravar_chave_gemini(
        conexao,
        CHAVE,
        _testador(None),
    )

    assert mensagem == MENSAGEM_CHAVE_NAO_TESTADA
    assert conexao.execute("SELECT COUNT(*) FROM settings").fetchone()[0] == 1


def test_motor_trocado_ao_vivo_avisa_a_tela_e_chama_o_aplicador(pasta: Path) -> None:
    app = FastAPI()
    aplicados: list[str] = []

    def abrir_banco() -> sqlite3.Connection:
        conexao = abrir(caminho_banco(pasta))
        migrar(conexao)
        return conexao

    registrar_rotas(
        app,
        abrir_banco=abrir_banco,
        login_m365=LoginM365(PerfilFalso()),  # type: ignore[arg-type]
        origens=ORIGENS,
        ao_mudar_motor=lambda motor: aplicados.append(motor) or motor == "foundry",
    )
    cliente = TestClient(app)

    ao_vivo = cliente.put("/alfred/configuracoes/motor", json={"motor": "foundry"})
    so_depois = cliente.put("/alfred/configuracoes/motor", json={"motor": "chatgpt"})

    assert ao_vivo.json()["mensagem"] == "Motor salvo e já em uso."
    assert "próxima vez" in so_depois.json()["mensagem"]
    assert aplicados == ["foundry", "chatgpt"]


def test_chave_salva_e_aplicada_ao_vivo_quando_o_motor_aceita(pasta: Path) -> None:
    app = FastAPI()
    recebidas: list[str] = []

    def abrir_banco() -> sqlite3.Connection:
        conexao = abrir(caminho_banco(pasta))
        migrar(conexao)
        return conexao

    def registrar(aplicador: Any) -> TestClient:
        registrar_rotas(
            app,
            abrir_banco=abrir_banco,
            login_m365=LoginM365(PerfilFalso()),  # type: ignore[arg-type]
            origens=ORIGENS,
            testar_chave=lambda _chave: True,
            ao_mudar_chave=aplicador,
        )
        return TestClient(app)

    cliente = registrar(lambda chave: recebidas.append(chave) or True)
    resposta = cliente.put("/alfred/configuracoes/chave-gemini", json={"valor": CHAVE})

    assert resposta.json()["mensagem"] == MENSAGEM_CHAVE_APLICADA
    assert recebidas == [CHAVE]


def test_chave_salva_sem_aplicacao_ao_vivo_pede_reinicio(pasta: Path) -> None:
    app = FastAPI()

    def abrir_banco() -> sqlite3.Connection:
        conexao = abrir(caminho_banco(pasta))
        migrar(conexao)
        return conexao

    registrar_rotas(
        app,
        abrir_banco=abrir_banco,
        login_m365=LoginM365(PerfilFalso()),  # type: ignore[arg-type]
        origens=ORIGENS,
        testar_chave=lambda _chave: True,
        ao_mudar_chave=lambda _chave: False,
    )
    resposta = TestClient(app).put("/alfred/configuracoes/chave-gemini", json={"valor": CHAVE})

    assert resposta.json()["mensagem"] == MENSAGEM_REINICIAR


def test_falha_do_login_do_365_vai_para_o_log_com_a_causa_e_sem_segredo(
    caplog: pytest.LogCaptureFixture,
) -> None:
    from alfred.browser.errors import ErroNavegador

    class PerfilQueNaoAbre:
        async def login_assistido(self, _url: str) -> None:
            try:
                raise OSError(f"chromium nao abriu key={CHAVE}")
            except OSError as causa:
                raise ErroNavegador("Não foi possível abrir o navegador do Alfred.") from causa

    login = LoginM365(PerfilQueNaoAbre())  # type: ignore[arg-type]

    with caplog.at_level("WARNING"):
        login._executar()

    assert login.estado()["estado"] == "erro"
    assert "chromium nao abriu" in caplog.text
    assert CHAVE not in caplog.text


def test_login_m365_registra_o_inicio_e_a_conclusao(caplog: pytest.LogCaptureFixture) -> None:
    login = LoginM365(PerfilFalso())  # type: ignore[arg-type]

    with caplog.at_level("INFO"):
        login._executar()

    assert "abrindo a janela do navegador" in caplog.text
    assert "Login do Microsoft 365 concluído" in caplog.text
    assert login.estado()["estado"] == "conectado"
