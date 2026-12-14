"""Rotas das automações no app (F7-T05, CA-12): listar, criar, editar, ligar e apagar.

Toda rota confere a origem, como as do chat. Função desconhecida, horário ou dias inválidos
voltam como 422 com a mensagem em pt-BR; automação inexistente, como 404.
"""

from __future__ import annotations

import dataclasses
import sqlite3
from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from alfred.automations import scheduler
from alfred.chat import conferir_origem


class EntradaAutomacao(BaseModel):
    nome: str = Field(min_length=1, max_length=200)
    funcao: str = Field(min_length=1, max_length=64)
    horario: str = Field(min_length=1, max_length=5)
    dias: str = Field(min_length=1, max_length=60)


class EntradaEdicao(BaseModel):
    nome: str | None = Field(default=None, max_length=200)
    horario: str | None = Field(default=None, max_length=5)
    dias: str | None = Field(default=None, max_length=60)


class EntradaAtiva(BaseModel):
    ativa: bool


def _para_dict(automacao: scheduler.Automacao) -> dict[str, Any]:
    return dataclasses.asdict(automacao)


def _erro_http(erro: scheduler.ErroAutomacao) -> HTTPException:
    status = 404 if isinstance(erro, scheduler.ErroAutomacaoNaoEncontrada) else 422
    return HTTPException(status_code=status, detail=str(erro))


def registrar_rotas_automacoes(
    app: FastAPI,
    *,
    abrir_banco: Callable[[], sqlite3.Connection],
    funcoes: Mapping[str, Callable[[], str]],
    origens: frozenset[str],
    relogio: Callable[[], datetime] = datetime.now,
) -> None:
    """Monta as rotas `/alfred/automacoes*`. `funcoes` diz o que pode ser agendado."""

    def com_banco(acao: Callable[[sqlite3.Connection], Any]) -> Any:
        conexao = abrir_banco()
        try:
            return acao(conexao)
        finally:
            conexao.close()

    @app.get("/alfred/automacoes")
    def listar(request: Request) -> dict[str, Any]:
        conferir_origem(request, origens)
        automacoes = com_banco(lambda c: [_para_dict(a) for a in scheduler.listar_automacoes(c)])
        return {"automacoes": automacoes, "funcoes": sorted(funcoes)}

    @app.post("/alfred/automacoes", status_code=201)
    def criar(request: Request, entrada: EntradaAutomacao) -> dict[str, Any]:
        conferir_origem(request, origens)
        try:
            criada = com_banco(
                lambda c: scheduler.criar_automacao(
                    c,
                    nome=entrada.nome,
                    funcao=entrada.funcao,
                    horario=entrada.horario,
                    dias=entrada.dias,
                    funcoes_registradas=funcoes,
                    agora=relogio(),
                )
            )
        except scheduler.ErroAutomacao as erro:
            raise _erro_http(erro) from erro
        return _para_dict(criada)

    @app.patch("/alfred/automacoes/{automacao_id}")
    def editar(request: Request, automacao_id: str, entrada: EntradaEdicao) -> dict[str, Any]:
        conferir_origem(request, origens)
        try:
            editada = com_banco(
                lambda c: scheduler.editar_automacao(
                    c,
                    automacao_id,
                    agora=relogio(),
                    nome=entrada.nome,
                    horario=entrada.horario,
                    dias=entrada.dias,
                )
            )
        except scheduler.ErroAutomacao as erro:
            raise _erro_http(erro) from erro
        return _para_dict(editada)

    @app.patch("/alfred/automacoes/{automacao_id}/ativa")
    def ligar_ou_desligar(
        request: Request, automacao_id: str, entrada: EntradaAtiva
    ) -> dict[str, Any]:
        conferir_origem(request, origens)

        def acao(c: sqlite3.Connection) -> scheduler.Automacao:
            scheduler.definir_ativa(c, automacao_id, entrada.ativa, relogio())
            return scheduler.ler_automacao(c, automacao_id)

        try:
            return _para_dict(com_banco(acao))
        except scheduler.ErroAutomacao as erro:
            raise _erro_http(erro) from erro

    @app.delete("/alfred/automacoes/{automacao_id}")
    def apagar(request: Request, automacao_id: str) -> dict[str, str]:
        conferir_origem(request, origens)

        def acao(c: sqlite3.Connection) -> None:
            scheduler.ler_automacao(c, automacao_id)  # 404 se não existir
            scheduler.apagar_automacao(c, automacao_id)

        try:
            com_banco(acao)
        except scheduler.ErroAutomacao as erro:
            raise _erro_http(erro) from erro
        return {"mensagem": "Automação apagada."}
