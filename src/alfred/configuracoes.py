"""Tela de configurações do Alfred: rotas e regras de gravação (F6-T04).

A chave do Gemini é gravada na tabela `settings` (SQLite local) e nunca volta inteira:
a API devolve só os últimos 4 caracteres. Se `GEMINI_API_KEY` existir no ambiente, ela tem
prioridade e a tela avisa. Chave nova vale depois de reiniciar o Alfred.

O login no Microsoft 365 reaproveita o login assistido da F3-T01: abre o navegador visível,
o usuário digita a senha dele, e o Alfred só acompanha a página. Nenhuma credencial passa pelo
Alfred.
"""

from __future__ import annotations

import asyncio
import logging
import re
import sqlite3
import threading
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, TypeVar

import httpx
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

from alfred import config
from alfred.browser.errors import ErroNavegador, LoginRequiredError
from alfred.browser.profile import PerfilNavegador
from alfred.chat import conferir_origem
from alfred.segredos import texto_da_excecao
from alfred.storage.db import gravar_setting, ler_settings

_log = logging.getLogger(__name__)

CHAVE_GEMINI = config.VARIAVEL_CHAVE_GEMINI
MOTORES_VALIDOS = ("gemini", "foundry", "chatgpt", "openai")
INTEGRACOES_VALIDAS = ("outlook_web", "teams_web", "whatsapp_baileys", "onedrive_folder")
URL_MICROSOFT_365 = "https://outlook.office.com/mail/"
PREFIXO_INTEGRACAO = "integracao."
_CHAVE_SEM_ESPACO = re.compile(r"^\S+$")
_TAMANHO_MINIMO_CHAVE = 20
_TAMANHO_MAXIMO_CHAVE = 200

MENSAGEM_REINICIAR = "Reinicie o Alfred para usar a nova chave."
MENSAGEM_CHAVE_APLICADA = "Chave salva e já em uso."
MENSAGEM_CHAVE_NAO_TESTADA = (
    "Chave salva, mas não consegui testá-la agora (sem conexão?). "
    "Reinicie o Alfred para usar a nova chave."
)
MENSAGEM_CHAVE_RECUSADA = (
    "O Google recusou essa chave. Confira se copiou a chave inteira e se ela está ativa "
    "no Google AI Studio."
)
URL_TESTE_CHAVE = "https://generativelanguage.googleapis.com/v1beta/models"
TIMEOUT_TESTE_CHAVE = 10.0
MENSAGEM_MOTOR_SALVO = "Motor salvo. Vale na próxima vez que o Alfred abrir."
MENSAGEM_MOTOR_APLICADO = "Motor salvo e já em uso."
MENSAGEM_PASTA_SALVA = "Pasta salva."
MENSAGEM_INTEGRACAO_ATUALIZADA = "Integração atualizada."
MENSAGEM_JANELA_ABERTA = "A janela de login já está aberta."
MENSAGEM_AGUARDANDO_LOGIN = "Entre na sua conta na janela que abriu."
MENSAGEM_ERRO_LOGIN_M365 = "Não consegui abrir a janela de login. Tente de novo."
MENSAGEM_CONECTADO_M365 = "Conta do Microsoft 365 conectada."
_T = TypeVar("_T")


class ErroConfiguracao(Exception):
    """Valor recusado. A mensagem é curta e em pt-BR, pronta para a tela."""


def mascarar_chave(chave: str | None) -> str | None:
    """Mostra só os 4 últimos caracteres. `None` quando não há chave."""
    if not chave:
        return None
    return "••••" + chave[-4:]


def validar_chave(valor: str) -> str:
    limpa = valor.strip()
    if not (_TAMANHO_MINIMO_CHAVE <= len(limpa) <= _TAMANHO_MAXIMO_CHAVE):
        raise ErroConfiguracao(
            "A chave do Gemini não tem o tamanho esperado. "
            "Confira se copiou só a chave e tente de novo."
        )
    if not _CHAVE_SEM_ESPACO.match(limpa):
        raise ErroConfiguracao("A chave não pode ter espaços. Copie só a chave e tente de novo.")
    return limpa


def validar_pasta(caminho: str) -> str:
    texto = caminho.strip()
    if not texto:
        raise ErroConfiguracao("Informe a pasta do OneDrive.")
    if not Path(texto).is_absolute():
        raise ErroConfiguracao("Informe o caminho completo da pasta do OneDrive.")
    if not Path(texto).is_dir():
        raise ErroConfiguracao("Não encontrei essa pasta. Confira o caminho.")
    return texto


def ler_configuracoes(
    conexao: sqlite3.Connection,
    ambiente: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Estado da tela. Nunca inclui a chave inteira."""
    guardados = ler_settings(conexao)
    chave_ambiente = (ambiente or {}).get(CHAVE_GEMINI, "").strip()
    chave_guardada = guardados.get(CHAVE_GEMINI, "").strip()
    integracoes = {
        nome: guardados.get(f"{PREFIXO_INTEGRACAO}{nome}") == "1" for nome in INTEGRACOES_VALIDAS
    }
    return {
        "motor_ativo": guardados.get("motor_ativo", config.ConfiguracaoAlfred().motor_ativo),
        "chave_gemini": {
            "mascarada": mascarar_chave(chave_ambiente or chave_guardada),
            "vem_do_ambiente": bool(chave_ambiente),
            "guardada": bool(chave_guardada),
        },
        "pasta_onedrive": guardados.get("pasta_onedrive") or None,
        "integracoes": integracoes,
    }


def testar_chave_gemini(chave: str, *, cliente: httpx.Client | None = None) -> bool:
    """Pergunta ao Google se a chave vale (lista de modelos, sem gastar cota de resposta).

    True: o Google aceitou. False: não deu para testar (sem rede ou erro do Google): a chave
    ainda pode ser gravada. Chave recusada levanta `ErroConfiguracao`. A chave vai só no
    cabeçalho e não é registrada em lugar nenhum.
    """
    dono = cliente is None
    http = cliente or httpx.Client(timeout=TIMEOUT_TESTE_CHAVE)
    try:
        resposta = http.get(
            URL_TESTE_CHAVE, headers={"x-goog-api-key": chave}, params={"pageSize": 1}
        )
    except httpx.HTTPError:
        return False
    finally:
        if dono:
            http.close()
    if resposta.status_code in (400, 401, 403):
        raise ErroConfiguracao(MENSAGEM_CHAVE_RECUSADA)
    # 429 quer dizer que a chave existe e só está sem cota agora.
    return resposta.status_code < 400 or resposta.status_code == 429


def gravar_chave_gemini(
    conexao: sqlite3.Connection,
    valor: str,
    testar: Callable[[str], bool] = testar_chave_gemini,
) -> str:
    """Testa e grava a chave guardada; devolve a mensagem para a tela."""
    chave = validar_chave(valor)
    testada = testar(chave)
    gravar_setting(conexao, CHAVE_GEMINI, chave)
    return MENSAGEM_REINICIAR if testada else MENSAGEM_CHAVE_NAO_TESTADA


def gravar_motor(conexao: sqlite3.Connection, motor: str) -> None:
    if motor not in MOTORES_VALIDOS:
        raise ErroConfiguracao("Escolha um motor da lista.")
    gravar_setting(conexao, "motor_ativo", motor)


def gravar_pasta_onedrive(conexao: sqlite3.Connection, caminho: str) -> None:
    gravar_setting(conexao, "pasta_onedrive", validar_pasta(caminho))


def gravar_integracao(conexao: sqlite3.Connection, nome: str, ligada: bool) -> None:
    if nome not in INTEGRACOES_VALIDAS:
        raise ErroConfiguracao("Essa integração não existe. Atualize a tela e tente de novo.")
    gravar_setting(conexao, f"{PREFIXO_INTEGRACAO}{nome}", "1" if ligada else "0")


class EntradaChave(BaseModel):
    valor: str


class EntradaMotor(BaseModel):
    motor: str


class EntradaPasta(BaseModel):
    caminho: str


class EntradaIntegracao(BaseModel):
    ligada: bool


class LoginM365:
    """Roda o login assistido em segundo plano e guarda o estado para a tela."""

    def __init__(self, perfil: PerfilNavegador, url: str = URL_MICROSOFT_365) -> None:
        self._perfil = perfil
        self._url = url
        self._trava = threading.Lock()
        self._estado = "nao_iniciado"
        self._mensagem = ""

    def estado(self) -> dict[str, str]:
        with self._trava:
            return {"estado": self._estado, "mensagem": self._mensagem}

    def iniciar(self) -> dict[str, str]:
        with self._trava:
            if self._estado == "aguardando":
                return {"estado": self._estado, "mensagem": MENSAGEM_JANELA_ABERTA}
            self._estado = "aguardando"
            self._mensagem = MENSAGEM_AGUARDANDO_LOGIN
        threading.Thread(target=self._executar, daemon=True).start()
        return self.estado()

    def _executar(self) -> None:
        _log.info("Login do Microsoft 365: abrindo a janela do navegador e esperando você entrar.")
        try:
            asyncio.run(self._perfil.login_assistido(self._url))
        except LoginRequiredError as erro:
            _log.warning("Login do Microsoft 365 não concluído:\n%s", texto_da_excecao(erro))
            self._definir("erro", str(erro))
        except ErroNavegador as erro:
            # `texto_da_excecao` inclui a causa original (ex.: o Chromium que não abriu).
            _log.warning(
                "O navegador do login do Microsoft 365 falhou:\n%s", texto_da_excecao(erro)
            )
            self._definir("erro", str(erro))
        except Exception as erro:
            # Sem repassar o texto da exceção; senão o estado ficaria "aguardando" para sempre.
            _log.error("O login do Microsoft 365 falhou:\n%s", texto_da_excecao(erro))
            self._definir("erro", MENSAGEM_ERRO_LOGIN_M365)
        else:
            _log.info("Login do Microsoft 365 concluído.")
            self._definir("conectado", MENSAGEM_CONECTADO_M365)

    def _definir(self, estado: str, mensagem: str) -> None:
        with self._trava:
            self._estado = estado
            self._mensagem = mensagem


def registrar_rotas(
    app: FastAPI,
    *,
    abrir_banco: Callable[[], sqlite3.Connection],
    login_m365: LoginM365,
    origens: frozenset[str],
    ambiente: Mapping[str, str] | None = None,
    ao_mudar_integracao: Callable[[str], None] | None = None,
    testar_chave: Callable[[str], bool] = testar_chave_gemini,
    ao_mudar_motor: Callable[[str], bool] | None = None,
    ao_mudar_chave: Callable[[str], bool] | None = None,
) -> None:
    """Monta as rotas `/alfred/configuracoes*`. `abrir_banco` devolve uma conexão já migrada.

    `ao_mudar_integracao` roda depois de uma integração ser salva (ex.: para subir o WhatsApp).
    `ao_mudar_motor` roda depois de o motor ser salvo e devolve True se já aplicou a troca
    (senão a troca só vale na próxima abertura do Alfred).
    `ao_mudar_chave` recebe a chave salva e devolve True se o motor já passou a usá-la.
    """

    def _com_banco(acao: Callable[[sqlite3.Connection], _T]) -> _T:
        conexao = abrir_banco()
        try:
            return acao(conexao)
        finally:
            conexao.close()

    def _erro(erro: ErroConfiguracao) -> HTTPException:
        return HTTPException(status_code=422, detail=str(erro))

    @app.get("/alfred/configuracoes")
    def ler(request: Request) -> dict[str, Any]:
        conferir_origem(request, origens)
        return _com_banco(lambda c: ler_configuracoes(c, ambiente or {}))

    @app.put("/alfred/configuracoes/chave-gemini")
    def chave(entrada: EntradaChave, request: Request) -> dict[str, str]:
        conferir_origem(request, origens)
        try:
            mensagem = _com_banco(lambda c: gravar_chave_gemini(c, entrada.valor, testar_chave))
        except ErroConfiguracao as erro:
            raise _erro(erro) from erro
        if ao_mudar_chave is not None and ao_mudar_chave(validar_chave(entrada.valor)):
            if mensagem == MENSAGEM_REINICIAR:
                mensagem = MENSAGEM_CHAVE_APLICADA
        return {"mensagem": mensagem}

    @app.put("/alfred/configuracoes/motor")
    def motor(entrada: EntradaMotor, request: Request) -> dict[str, str]:
        conferir_origem(request, origens)
        try:
            _com_banco(lambda c: gravar_motor(c, entrada.motor))
        except ErroConfiguracao as erro:
            raise _erro(erro) from erro
        aplicado = ao_mudar_motor is not None and ao_mudar_motor(entrada.motor)
        return {"mensagem": MENSAGEM_MOTOR_APLICADO if aplicado else MENSAGEM_MOTOR_SALVO}

    @app.put("/alfred/configuracoes/pasta-onedrive")
    def pasta(entrada: EntradaPasta, request: Request) -> dict[str, str]:
        conferir_origem(request, origens)
        try:
            _com_banco(lambda c: gravar_pasta_onedrive(c, entrada.caminho))
        except ErroConfiguracao as erro:
            raise _erro(erro) from erro
        return {"mensagem": MENSAGEM_PASTA_SALVA}

    @app.put("/alfred/configuracoes/integracoes/{nome}")
    def integracao(nome: str, entrada: EntradaIntegracao, request: Request) -> dict[str, str]:
        conferir_origem(request, origens)
        try:
            _com_banco(lambda c: gravar_integracao(c, nome, entrada.ligada))
        except ErroConfiguracao as erro:
            raise _erro(erro) from erro
        if ao_mudar_integracao is not None:
            ao_mudar_integracao(nome)
        return {"mensagem": MENSAGEM_INTEGRACAO_ATUALIZADA}

    @app.get("/alfred/configuracoes/microsoft-365")
    def estado_m365(request: Request) -> dict[str, str]:
        conferir_origem(request, origens)
        return login_m365.estado()

    @app.post("/alfred/configuracoes/microsoft-365/entrar")
    def entrar_m365(request: Request) -> dict[str, str]:
        conferir_origem(request, origens)
        return login_m365.iniciar()
