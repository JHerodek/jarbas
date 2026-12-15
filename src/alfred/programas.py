"""Programas que o Alfred pode abrir: lista do próprio usuário, validada e guardada em `settings`.

A voz e o motor só informam um **nome**; o caminho vem desta lista. Nenhum argumento é aceito.
"""

from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path, PureWindowsPath
from typing import TYPE_CHECKING, Any

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from alfred.storage.db import gravar_setting

if TYPE_CHECKING:
    from alfred.servicos import Servicos

CHAVE_SETTINGS = "programas"
MAXIMO_PROGRAMAS = 50
TAMANHO_MAXIMO_NOME = 40
TAMANHO_MAXIMO_CAMINHO = 260
EXTENSOES_PERMITIDAS = frozenset({".exe", ".lnk"})
_CARACTERES_PROIBIDOS = set('<>"|*?')


class ErroProgramas(ValueError):
    """Lista de programas inválida. A mensagem é para o usuário, em pt-BR."""


@dataclass(frozen=True)
class Programa:
    nome: str
    caminho: str


def chave_do_nome(nome: str) -> str:
    return " ".join(nome.split()).casefold()


PALAVRAS_IGNORADAS = ("uninstall", "desinstal", "readme", "leia-me", "license", "licença")


def pastas_do_menu_iniciar(ambiente: Mapping[str, str] | None = None) -> list[Path]:
    """Pastas de atalhos do Menu Iniciar (de todos os usuários e do usuário atual)."""
    env = os.environ if ambiente is None else ambiente
    pastas = []
    for variavel in ("ProgramData", "APPDATA"):
        base = env.get(variavel)
        if base:
            pastas.append(Path(base) / "Microsoft" / "Windows" / "Start Menu" / "Programs")
    return pastas


def descobrir_instalados(pastas: Sequence[Path] | None = None) -> list[Programa]:
    """Programas instalados, lidos dos atalhos (.lnk) do Menu Iniciar. Só leitura.

    Fora do Windows (ou sem as pastas) devolve lista vazia.
    """
    achados: dict[str, Programa] = {}
    for pasta in pastas_do_menu_iniciar() if pastas is None else pastas:
        try:
            atalhos = sorted(pasta.rglob("*.lnk"))
        except OSError:
            continue
        for atalho in atalhos:
            nome = " ".join(atalho.stem.split())
            if not nome or len(nome) > TAMANHO_MAXIMO_NOME:
                continue
            if any(palavra in nome.casefold() for palavra in PALAVRAS_IGNORADAS):
                continue
            achados.setdefault(chave_do_nome(nome), Programa(nome=nome, caminho=str(atalho)))
    return sorted(achados.values(), key=lambda p: chave_do_nome(p.nome))


def juntar_programas(
    cadastrados: Sequence[Programa], instalados: Sequence[Programa]
) -> list[Programa]:
    """Cadastrados primeiro; um instalado com o mesmo nome de um cadastrado é descartado."""
    chaves = {chave_do_nome(p.nome) for p in cadastrados}
    extras = [p for p in instalados if chave_do_nome(p.nome) not in chaves]
    return [*cadastrados, *extras]


def validar_programa(nome: str, caminho: str) -> Programa:
    nome_limpo = " ".join(nome.split())
    caminho_limpo = caminho.strip()
    if not nome_limpo or len(nome_limpo) > TAMANHO_MAXIMO_NOME:
        raise ErroProgramas(f"O nome do programa deve ter de 1 a {TAMANHO_MAXIMO_NOME} caracteres.")
    if (
        not caminho_limpo
        or len(caminho_limpo) > TAMANHO_MAXIMO_CAMINHO
        or any(c in _CARACTERES_PROIBIDOS or ord(c) < 32 for c in caminho_limpo)
    ):
        raise ErroProgramas(f"O caminho de “{nome_limpo}” não é válido.")
    caminho_windows = PureWindowsPath(caminho_limpo)
    if not caminho_windows.is_absolute() or not caminho_windows.drive:
        raise ErroProgramas(
            f"O caminho de “{nome_limpo}” precisa ser completo, como C:\\Programas\\app.exe."
        )
    if caminho_windows.suffix.lower() not in EXTENSOES_PERMITIDAS:
        raise ErroProgramas(f"O caminho de “{nome_limpo}” deve terminar em .exe ou .lnk.")
    return Programa(nome_limpo, caminho_limpo)


def validar_lista(itens: list[Mapping[str, Any]]) -> list[Programa]:
    if len(itens) > MAXIMO_PROGRAMAS:
        raise ErroProgramas(f"No máximo {MAXIMO_PROGRAMAS} programas.")
    vistos: set[str] = set()
    programas: list[Programa] = []
    for item in itens:
        programa = validar_programa(str(item.get("nome", "")), str(item.get("caminho", "")))
        chave = chave_do_nome(programa.nome)
        if chave in vistos:
            raise ErroProgramas(f"O nome “{programa.nome}” está repetido.")
        vistos.add(chave)
        programas.append(programa)
    return programas


def ler_programas(guardados: Mapping[str, str]) -> list[Programa]:
    """Lista guardada; valor ausente ou estragado vira lista vazia (nunca abre nada)."""
    bruto = guardados.get(CHAVE_SETTINGS)
    if not bruto:
        return []
    try:
        itens = json.loads(bruto)
        return validar_lista(itens)
    except (ValueError, TypeError, AttributeError):
        return []


def gravar_programas(conexao: sqlite3.Connection, programas: list[Programa]) -> None:
    gravar_setting(conexao, CHAVE_SETTINGS, json.dumps([asdict(p) for p in programas]))


class EntradaPrograma(BaseModel):
    nome: str = Field(max_length=200)
    caminho: str = Field(max_length=1000)


class EntradaProgramas(BaseModel):
    programas: list[EntradaPrograma] = Field(max_length=500)


def registrar_rotas_programas(
    app: FastAPI,
    *,
    servicos: Servicos,
    origens: frozenset[str],
    abrir_banco: Callable[[], sqlite3.Connection] | None = None,
) -> None:
    """Monta `GET` e `PUT /alfred/programas`."""
    # Import tardio: alfred.chat importa o catálogo de ferramentas, que importa este módulo.
    from alfred.chat import conferir_origem

    banco = abrir_banco or servicos.abrir_conexao

    @app.get("/alfred/programas")
    def listar(request: Request) -> dict[str, Any]:
        conferir_origem(request, origens)
        programas = ler_programas(servicos.configuracoes_guardadas())
        return {"programas": [asdict(p) for p in programas]}

    @app.put("/alfred/programas")
    def salvar(request: Request, entrada: EntradaProgramas) -> dict[str, Any]:
        conferir_origem(request, origens)
        try:
            programas = validar_lista([p.model_dump() for p in entrada.programas])
        except ErroProgramas as erro:
            raise HTTPException(status_code=422, detail=str(erro)) from erro
        conexao = banco()
        try:
            gravar_programas(conexao, programas)
        finally:
            conexao.close()
        return {"programas": [asdict(p) for p in programas]}
