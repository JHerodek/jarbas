"""Rota da tela de Ferramentas: a lista fechada do Alfred, só para leitura.

A rota não executa ferramenta nem abre navegador: monta o catálogo (que não lê nem abre nada
até a hora da chamada) e descreve cada item. Quem aciona ferramenta é o chat, com o portão.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any

from fastapi import FastAPI, Request

from alfred.chat import conferir_origem
from alfred.tools.catalogo import (
    ENVIO_EMAIL_HABILITADO,
    ESQUEMAS,
    INTEGRACAO_DA_FERRAMENTA,
    criar_catalogo,
)
from alfred.tools.email_reply import NOME_FERRAMENTA as NOME_EMAIL
from alfred.tools.registry import Ferramenta, TipoFerramenta

if TYPE_CHECKING:
    from alfred.servicos import Servicos

_TIPO_NA_API = {
    TipoFerramenta.LEITURA: "leitura",
    TipoFerramenta.LOCAL: "local",
    TipoFerramenta.EXTERNA: "externa",
}

NOTA_ENVIO_EMAIL_DESLIGADO = (
    "O envio de e-mail está desligado nesta versão: o texto é só exibido e nada é enviado."
)


def _descricao(ferramenta: Ferramenta) -> str:
    esquema = ESQUEMAS.get(ferramenta.nome)
    if esquema is not None:
        return str(esquema["function"]["description"])
    return ferramenta.descricao


def _nota(nome: str) -> str | None:
    if nome == NOME_EMAIL and not ENVIO_EMAIL_HABILITADO:
        return NOTA_ENVIO_EMAIL_DESLIGADO
    return None


def descrever_ferramentas(
    ferramentas: Mapping[str, Ferramenta], integracao_ligada: Callable[[str], bool]
) -> list[dict[str, Any]]:
    """Uma linha por ferramenta da lista fechada, na ordem do catálogo."""
    itens: list[dict[str, Any]] = []
    for nome, ferramenta in ferramentas.items():
        integracao = INTEGRACAO_DA_FERRAMENTA.get(nome)
        externa = ferramenta.tipo is TipoFerramenta.EXTERNA
        itens.append(
            {
                "nome": nome,
                "descricao": _descricao(ferramenta),
                "tipo": _TIPO_NA_API[ferramenta.tipo],
                "pede_confirmacao": externa,
                "integracao": integracao,
                "integracao_ligada": True if integracao is None else integracao_ligada(integracao),
                "nota": _nota(nome),
            }
        )
    return itens


def registrar_rotas_ferramentas(
    app: FastAPI,
    *,
    servicos: Servicos,
    origens: frozenset[str],
    catalogo: Callable[[Servicos], Mapping[str, Ferramenta]] = criar_catalogo,
) -> None:
    """Monta `GET /alfred/ferramentas`."""

    @app.get("/alfred/ferramentas")
    def listar(request: Request) -> dict[str, Any]:
        conferir_origem(request, origens)
        return {
            "ferramentas": descrever_ferramentas(catalogo(servicos), servicos.integracao_ligada)
        }
