"""Lista fechada das ferramentas do Alfred.

Toda ferramenta é `leitura` (só lê, roda direto), `local` (age só no computador do
usuário, de forma reversível ou restrita a uma lista dele, e roda direto) ou `externa`
(muda algo fora do Alfred e só roda com confirmação na tela). Nenhum motor registra
ferramenta nova: a lista é fechada e vive aqui.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Any


class TipoFerramenta(StrEnum):
    LEITURA = "read"
    LOCAL = "local"
    EXTERNA = "external"


Executor = Callable[[Mapping[str, Any]], str]
Descritor = Callable[[Mapping[str, Any]], str]


@dataclass(frozen=True)
class Ferramenta:
    """Uma ferramenta: nome, tipo, o que ela faz e como descrever a ação antes de rodar."""

    nome: str
    tipo: TipoFerramenta
    descricao: str
    executor: Executor
    descrever: Descritor
    # Só para `local`: se devolver True para estes argumentos, esta chamada pede confirmação.
    exige_confirmacao: Callable[[Mapping[str, Any]], bool] | None = None


# Lista fechada. As ferramentas reais chegam nas tarefas F3 a F5.
FERRAMENTAS_ALFRED: Mapping[str, Ferramenta] = MappingProxyType({})
