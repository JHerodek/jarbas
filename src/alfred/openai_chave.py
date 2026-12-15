"""Motor OpenAI por chave de API: guarda a chave, entrega ao motor e expõe as rotas da tela.

Spec: specs/motor-openai/spec.md. Usa o mesmo cliente da API Responses do login com o ChatGPT
(`engines/chatgpt.py`); só muda de onde vem o token. A chave vem de `OPENAI_API_KEY` (ambiente)
ou da tabela `settings` do SQLite local, e nunca sai daqui: as rotas devolvem só os 4 últimos
caracteres.
"""

from __future__ import annotations

import os
import re
import sqlite3
from collections.abc import Callable, Mapping
from typing import Any, TypeVar

import httpx
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

from alfred.chat import conferir_origem
from alfred.engines.chatgpt import ChatGPTEngine, ErroChatGPT
from alfred.storage.db import apagar_setting, gravar_setting, ler_settings

VARIAVEL_CHAVE = "OPENAI_API_KEY"
CHAVE_GUARDADA = "openai.chave"
CHAVE_MODELO = "openai.modelo"
_TAMANHO_MINIMO = 20
_TAMANHO_MAXIMO = 300
_SEM_ESPACO = re.compile(r"^\S+$")

MENSAGEM_RECUSADA = "A OpenAI recusou a chave. Confira se ela está ativa e se a conta tem saldo."
MENSAGEM_SEM_CHAVE = "Falta a chave da OpenAI. Informe a chave nas Configurações."
MENSAGEM_TAMANHO = (
    "A chave da OpenAI não tem o tamanho esperado. Confira se copiou só a chave e tente de novo."
)
MENSAGEM_ESPACOS = "A chave não pode ter espaços. Copie só a chave e tente de novo."
MENSAGEM_SALVA = "Chave salva. Reinicie o Alfred para usá-la."
MENSAGEM_REMOVIDA = "Chave removida deste computador."
MENSAGEM_MODELO = "Modelo salvo. Vale na próxima vez que o Alfred abrir."
_T = TypeVar("_T")


class ErroChaveOpenAI(Exception):
    """Chave recusada na entrada. A mensagem é curta e em pt-BR, pronta para a tela."""


def validar_chave_openai(valor: str) -> str:
    limpa = valor.strip()
    if not (_TAMANHO_MINIMO <= len(limpa) <= _TAMANHO_MAXIMO):
        raise ErroChaveOpenAI(MENSAGEM_TAMANHO)
    if not _SEM_ESPACO.match(limpa):
        raise ErroChaveOpenAI(MENSAGEM_ESPACOS)
    return limpa


def _mascarar(chave: str) -> str:
    return "••••" + chave[-4:]


class GerenteOpenAI:
    """Guarda a chave e o modelo e cria o motor da OpenAI com chave de API."""

    def __init__(
        self,
        abrir_banco: Callable[[], sqlite3.Connection],
        *,
        ambiente: Mapping[str, str] | None = None,
        cliente: httpx.Client | None = None,
    ) -> None:
        self._abrir_banco = abrir_banco
        self._ambiente = os.environ if ambiente is None else ambiente
        self._cliente = cliente

    def _com_banco(self, acao: Callable[[sqlite3.Connection], _T]) -> _T:
        conexao = self._abrir_banco()
        try:
            return acao(conexao)
        finally:
            conexao.close()

    def _guardado(self, nome: str) -> str:
        valores: dict[str, str] = self._com_banco(ler_settings)
        return valores.get(nome, "").strip()

    def chave(self) -> str | None:
        """A chave do ambiente tem prioridade sobre a digitada na tela."""
        return (
            self._ambiente.get(VARIAVEL_CHAVE, "").strip() or self._guardado(CHAVE_GUARDADA) or None
        )

    def estado(self) -> dict[str, Any]:
        do_ambiente = self._ambiente.get(VARIAVEL_CHAVE, "").strip()
        guardada = self._guardado(CHAVE_GUARDADA)
        efetiva = do_ambiente or guardada
        return {
            "conectada": bool(efetiva),
            "mascarada": _mascarar(efetiva) if efetiva else None,
            "vem_do_ambiente": bool(do_ambiente),
            "modelo": self.modelo(),
        }

    def gravar_chave(self, valor: str) -> str:
        chave = validar_chave_openai(valor)
        self._com_banco(lambda c: gravar_setting(c, CHAVE_GUARDADA, chave))
        return MENSAGEM_SALVA

    def apagar_chave(self) -> None:
        self._com_banco(lambda c: apagar_setting(c, CHAVE_GUARDADA))
        self._com_banco(lambda c: apagar_setting(c, CHAVE_MODELO))

    def modelo(self) -> str | None:
        return self._guardado(CHAVE_MODELO) or None

    def definir_modelo(self, modelo: str) -> None:
        self._com_banco(lambda c: gravar_setting(c, CHAVE_MODELO, modelo))

    def token(self, renovar: bool = False) -> str:
        """Provedor do motor. Chave não se renova: depois de um 401 a chave está recusada."""
        if renovar:
            raise ErroChatGPT(MENSAGEM_RECUSADA, 401)
        chave = self.chave()
        if chave is None:
            raise ErroChatGPT(MENSAGEM_SEM_CHAVE)
        return chave

    def criar_motor(self) -> ChatGPTEngine:
        return ChatGPTEngine(
            self.token, cliente=self._cliente, mensagem_autenticacao=MENSAGEM_RECUSADA
        )


class EntradaChave(BaseModel):
    valor: str


class EntradaModelo(BaseModel):
    modelo: str


def registrar_rotas_openai(
    app: FastAPI, gerente: GerenteOpenAI, *, origens: frozenset[str]
) -> None:
    @app.get("/alfred/openai/estado")
    def estado() -> dict[str, Any]:
        return gerente.estado()

    @app.put("/alfred/openai/chave")
    def chave(entrada: EntradaChave, request: Request) -> dict[str, str]:
        conferir_origem(request, origens)
        try:
            return {"mensagem": gerente.gravar_chave(entrada.valor)}
        except ErroChaveOpenAI as erro:
            raise HTTPException(status_code=422, detail=str(erro)) from erro

    @app.delete("/alfred/openai/chave")
    def remover(request: Request) -> dict[str, str]:
        conferir_origem(request, origens)
        gerente.apagar_chave()
        return {"mensagem": MENSAGEM_REMOVIDA}

    @app.get("/alfred/openai/modelos")
    def modelos(request: Request) -> dict[str, Any]:
        conferir_origem(request, origens)
        if gerente.chave() is None:
            raise HTTPException(status_code=409, detail=MENSAGEM_SEM_CHAVE)
        motor = gerente.criar_motor()
        try:
            return {"modelos": motor.list_models(), "escolhido": gerente.modelo()}
        except Exception as erro:  # a mensagem do motor já é para o usuário e não leva a chave
            raise HTTPException(status_code=502, detail=str(erro)) from erro
        finally:
            motor.close()

    @app.put("/alfred/openai/modelo")
    def modelo(entrada: EntradaModelo, request: Request) -> dict[str, str]:
        conferir_origem(request, origens)
        if gerente.chave() is None:
            raise HTTPException(status_code=409, detail=MENSAGEM_SEM_CHAVE)
        escolhido = entrada.modelo.strip()
        if not escolhido or len(escolhido) > 100:
            raise HTTPException(status_code=422, detail="Escolha um modelo da lista.")
        gerente.definir_modelo(escolhido)
        return {"mensagem": MENSAGEM_MODELO}
