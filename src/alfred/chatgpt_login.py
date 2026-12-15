"""Login com o ChatGPT no app: listener de loopback, credenciais guardadas e rotas da tela.

Spec: specs/motor-openai/spec.md. O fluxo OAuth em si está em `engines/chatgpt_auth.py`; aqui
ficam a escuta em `127.0.0.1` (só durante o login, uma vez só, com prazo), o armazenamento na
tabela `settings` do SQLite local e as rotas `/alfred/chatgpt/*`.

Os tokens nunca saem daqui: as rotas devolvem só estado, e-mail e modelo.
"""

from __future__ import annotations

import html
import http.server
import secrets
import socketserver
import sqlite3
import threading
import time
import webbrowser
from collections.abc import Callable
from typing import Any, TypeVar
from urllib.parse import parse_qsl, urlsplit

import httpx
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

from alfred.chat import conferir_origem
from alfred.engines import chatgpt_auth as auth
from alfred.engines.chatgpt import ChatGPTEngine
from alfred.storage.db import apagar_setting, gravar_setting, ler_settings

CHAVE_CREDENCIAIS = "chatgpt.credenciais"
CHAVE_ID_COMPUTADOR = "chatgpt.id_computador"
CHAVE_MODELO = "chatgpt.modelo"
PORTA_PREFERIDA = 1455
PRAZO_LOGIN_SEGUNDOS = 300.0
TEMPO_CONEXAO_SEGUNDOS = 5.0
HOST_LOCAL = "127.0.0.1"

MENSAGEM_FALHA_INESPERADA = "Não consegui concluir o login. Tente entrar de novo."
MENSAGEM_PORTA = "Não consegui abrir a porta local do login. Feche outros programas e tente."
MENSAGEM_SEM_LOGIN = "Entre com o ChatGPT nas Configurações primeiro."
MENSAGEM_ENTRAR_PRIMEIRO = "Entre com o ChatGPT para escolher o modelo."
MENSAGEM_CONECTADO = "Conta do ChatGPT conectada."
MENSAGEM_AGUARDANDO = "Termine o login na aba que abriu no navegador."
MENSAGEM_SAIU = "Você saiu da conta do ChatGPT neste computador."
PAGINA_OK = "Pronto! Pode fechar esta aba e voltar ao Alfred."
_T = TypeVar("_T")


class _ServidorLocal(socketserver.ThreadingMixIn, socketserver.TCPServer):
    """Uma thread por conexão: uma conexão aberta e muda (preconnect do navegador) não trava."""

    allow_reuse_address = False
    daemon_threads = True


class GerenteChatGPT:
    """Guarda as credenciais, conduz o login e entrega o token ao motor."""

    def __init__(
        self,
        abrir_banco: Callable[[], sqlite3.Connection],
        *,
        cliente: httpx.Client | None = None,
        abrir_navegador: Callable[[str], Any] = webbrowser.open,
        relogio: Callable[[], float] = time.time,
        portas: tuple[int, ...] = (PORTA_PREFERIDA, 0),
    ) -> None:
        self._abrir_banco = abrir_banco
        self._cliente = cliente or httpx.Client()
        self._abrir_navegador = abrir_navegador
        self._relogio = relogio
        self._portas = portas
        self._trava = threading.RLock()
        # Só uma renovação por vez (o refresh token rotaciona), sem segurar `_trava`: a rede
        # pode demorar e a tela precisa continuar lendo o estado.
        self._trava_renovacao = threading.Lock()
        self._estado = "nao_iniciado"
        self._mensagem = ""
        self._servidor: _ServidorLocal | None = None
        self._tentativa: auth.Tentativa | None = None

    # --- armazenamento -------------------------------------------------------------------
    def _com_banco(self, acao: Callable[[sqlite3.Connection], _T]) -> _T:
        conexao = self._abrir_banco()
        try:
            return acao(conexao)
        finally:
            conexao.close()

    def _ler(self, chave: str) -> str | None:
        valores: dict[str, str] = self._com_banco(ler_settings)
        return valores.get(chave)

    def credenciais(self) -> auth.Credenciais | None:
        bruto = self._ler(CHAVE_CREDENCIAIS)
        if not bruto:
            return None
        try:
            return auth.Credenciais.de_json(bruto)
        except auth.ErroLoginChatGPT:
            return None

    def _guardar(self, credenciais: auth.Credenciais) -> None:
        self._com_banco(lambda c: gravar_setting(c, CHAVE_CREDENCIAIS, credenciais.em_json()))

    def _id_do_computador(self) -> str:
        existente = self._ler(CHAVE_ID_COMPUTADOR)
        if existente:
            return existente
        novo = auth.novo_id_do_computador()
        self._com_banco(lambda c: gravar_setting(c, CHAVE_ID_COMPUTADOR, novo))
        return novo

    def modelo(self) -> str | None:
        return self._ler(CHAVE_MODELO) or None

    def definir_modelo(self, modelo: str) -> None:
        self._com_banco(lambda c: gravar_setting(c, CHAVE_MODELO, modelo))

    # --- estado para a tela --------------------------------------------------------------
    def estado(self) -> dict[str, Any]:
        credenciais = self.credenciais()
        with self._trava:
            estado, mensagem = self._estado, self._mensagem
        if credenciais is not None and estado not in ("aguardando", "erro"):
            estado, mensagem = "conectado", MENSAGEM_CONECTADO
        return {
            "estado": estado,
            "mensagem": mensagem,
            "conectado": credenciais is not None,
            "email": credenciais.email if credenciais else None,
            "modelo": self.modelo(),
        }

    def _definir(self, estado: str, mensagem: str) -> None:
        with self._trava:
            self._estado = estado
            self._mensagem = mensagem

    # --- token para o motor --------------------------------------------------------------
    def token(self, renovar: bool = False) -> str:
        """Access token válido, renovado quando perto de vencer (ou quando `renovar`)."""
        with self._trava_renovacao:
            atuais = self.credenciais()
            if atuais is None:
                raise auth.ErroLoginChatGPT(MENSAGEM_SEM_LOGIN)
            if not renovar and not atuais.vencida(self._relogio()):
                return atuais.access_token
            try:
                novas = auth.renovar(atuais, cliente=self._cliente, agora=self._relogio())
            except auth.SessaoExpirada:
                # Só um refresh token inutilizável apaga o login; falha de rede, não.
                self._com_banco(lambda c: apagar_setting(c, CHAVE_CREDENCIAIS))
                raise
            self._guardar(novas)
            return novas.access_token

    def criar_motor(self) -> ChatGPTEngine:
        return ChatGPTEngine(self.token)

    # --- login ---------------------------------------------------------------------------
    def iniciar_login(self) -> dict[str, Any]:
        with self._trava:
            if self._estado == "aguardando" and self._servidor is not None:
                return {**self.estado(), "url": None}
            self._fechar_servidor()
            # Lê o banco antes de abrir a porta: se falhar, nenhuma porta fica ocupada.
            existentes = self.credenciais()
            id_do_computador = self._id_do_computador()
            servidor = self._abrir_servidor()
            try:
                tentativa = auth.nova_tentativa(
                    porta=int(servidor.server_address[1]),
                    id_do_computador=id_do_computador,
                    client_id=existentes.client_id if existentes else None,
                )
                dica = existentes.id_token if existentes else None
                url = auth.url_de_autorizacao(tentativa, id_token_dica=dica)
            except Exception:
                servidor.server_close()
                raise
            self._tentativa = tentativa
            self._servidor = servidor
            self._estado, self._mensagem = "aguardando", MENSAGEM_AGUARDANDO
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        # Daemon: um prazo pendente nunca pode segurar o encerramento do app (nem dos testes).
        prazo = threading.Timer(PRAZO_LOGIN_SEGUNDOS, self._expirar, args=(tentativa,))
        prazo.daemon = True
        prazo.start()
        self._abrir_navegador(url)
        return {**self.estado(), "url": url}

    def _abrir_servidor(self) -> _ServidorLocal:
        gerente = self

        class Tratador(http.server.BaseHTTPRequestHandler):
            timeout = TEMPO_CONEXAO_SEGUNDOS  # conexão que não envia nada é derrubada

            def do_GET(self) -> None:  # noqa: N802 (nome exigido pelo http.server)
                partes = urlsplit(self.path)
                if partes.path != auth.CAMINHO_CALLBACK:
                    self.send_error(404)
                    return
                consulta = dict(parse_qsl(partes.query))
                mensagem = gerente._concluir(consulta)
                corpo = f"<!doctype html><meta charset=utf-8><p>{html.escape(mensagem)}</p>"
                dados = corpo.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(dados)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(dados)

            def log_message(self, formato: str, *args: object) -> None:
                return  # a URL do callback leva o código de autorização: nada em log

        ultimo: OSError | None = None
        for porta in self._portas:
            try:
                return _ServidorLocal((HOST_LOCAL, porta), Tratador)
            except OSError as erro:
                ultimo = erro
        raise auth.ErroLoginChatGPT(MENSAGEM_PORTA) from ultimo

    def _concluir(self, consulta: dict[str, str]) -> str:
        """Roda no callback, uma única vez: valida, troca o código e guarda as credenciais."""
        with self._trava:
            tentativa = self._tentativa
            if tentativa is None:
                return auth.MENSAGEM_CALLBACK_INVALIDO
            # Pedido de outra página (state errado) não gasta a tentativa do login em andamento.
            if not secrets.compare_digest(
                consulta.get("state", "").encode(), tentativa.estado.encode()
            ):
                return auth.MENSAGEM_CALLBACK_INVALIDO
            self._tentativa = None  # o código vale uma vez; um segundo pedido cai aqui
        try:
            retorno = auth.validar_callback(consulta, tentativa)
            credenciais = auth.trocar_codigo(
                retorno, tentativa, cliente=self._cliente, agora=self._relogio()
            )
            self._guardar(credenciais)
        except auth.ErroLoginChatGPT as erro:
            self._definir("erro", str(erro))
            mensagem = str(erro)
        except Exception:  # banco, JWKS malformado...: o login termina em erro, nunca fica preso
            self._definir("erro", MENSAGEM_FALHA_INESPERADA)
            mensagem = MENSAGEM_FALHA_INESPERADA
        else:
            self._definir("conectado", MENSAGEM_CONECTADO)
            mensagem = PAGINA_OK
        threading.Thread(target=self._fechar_servidor, daemon=True).start()
        return mensagem

    def _expirar(self, tentativa: auth.Tentativa) -> None:
        with self._trava:
            if self._tentativa is not tentativa:
                return
            self._tentativa = None
            self._definir("erro", "O login demorou demais. Tente entrar de novo.")
        self._fechar_servidor()

    def _fechar_servidor(self) -> None:
        with self._trava:
            servidor, self._servidor = self._servidor, None
        if servidor is not None:
            servidor.shutdown()
            servidor.server_close()

    def sair(self) -> None:
        self._fechar_servidor()
        with self._trava:
            self._tentativa = None
            self._com_banco(lambda c: apagar_setting(c, CHAVE_CREDENCIAIS))
            self._com_banco(lambda c: apagar_setting(c, CHAVE_MODELO))
            self._estado, self._mensagem = "nao_iniciado", MENSAGEM_SAIU


class EntradaModelo(BaseModel):
    modelo: str


def registrar_rotas_chatgpt(
    app: FastAPI, gerente: GerenteChatGPT, *, origens: frozenset[str]
) -> None:
    @app.get("/alfred/chatgpt/estado")
    def estado() -> dict[str, Any]:
        return gerente.estado()

    @app.post("/alfred/chatgpt/entrar")
    def entrar(request: Request) -> dict[str, Any]:
        conferir_origem(request, origens)
        try:
            return gerente.iniciar_login()
        except auth.ErroLoginChatGPT as erro:
            raise HTTPException(status_code=503, detail=str(erro)) from erro

    @app.post("/alfred/chatgpt/sair")
    def sair(request: Request) -> dict[str, str]:
        conferir_origem(request, origens)
        gerente.sair()
        return {"mensagem": MENSAGEM_SAIU}

    @app.get("/alfred/chatgpt/modelos")
    def modelos(request: Request) -> dict[str, Any]:
        conferir_origem(request, origens)
        if gerente.credenciais() is None:
            raise HTTPException(status_code=409, detail=MENSAGEM_ENTRAR_PRIMEIRO)
        motor = gerente.criar_motor()
        try:
            return {"modelos": motor.list_models(), "escolhido": gerente.modelo()}
        except Exception as erro:  # a mensagem do motor já é para o usuário; sem token nela
            raise HTTPException(status_code=502, detail=str(erro)) from erro
        finally:
            motor.close()

    @app.put("/alfred/chatgpt/modelo")
    def modelo(entrada: EntradaModelo, request: Request) -> dict[str, str]:
        conferir_origem(request, origens)
        if gerente.credenciais() is None:
            raise HTTPException(status_code=409, detail=MENSAGEM_ENTRAR_PRIMEIRO)
        escolhido = entrada.modelo.strip()
        if not escolhido or len(escolhido) > 100:
            raise HTTPException(status_code=422, detail="Escolha um modelo da lista.")
        gerente.definir_modelo(escolhido)
        return {"mensagem": "Modelo salvo. Vale na próxima vez que o Alfred abrir."}
