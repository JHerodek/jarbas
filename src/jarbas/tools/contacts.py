"""Busca de contato por nome e apelido, sem acento nem maiúscula (F8-T06).

O Jarbas não guarda contato: lê o contato de cada app na hora (aqui, o Outlook clássico).
Ao motor vai só o nome; e-mail e telefone ficam na resolução e aparecem só na tela de
confirmação.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from jarbas.tools.registry import ToolError
from jarbas.tools.text import fold


@dataclass(frozen=True)
class ContactRecord:
    """Um contato como o app o guarda: nome completo, apelidos e e-mail principal."""

    name: str
    aliases: tuple[str, ...]
    email: str


def find_contacts(records: Iterable[ContactRecord], query: str) -> list[ContactRecord]:
    """Contatos cujo nome ou apelido é igual ao pedido; sem igual, os que o contêm."""
    needle = fold(query.strip())
    if not needle:
        raise ToolError("diga o nome do contato")
    pool = list(records)
    exact = [r for r in pool if needle in {fold(x) for x in (r.name, *r.aliases)}]
    if exact:
        return exact
    return [r for r in pool if any(needle in fold(x) for x in (r.name, *r.aliases))]


def resolve_contact(records: Iterable[ContactRecord], query: str) -> ContactRecord:
    """Um contato só. Nenhum ou vários: `ToolError`, sem listar contatos ao motor."""
    found = find_contacts(records, query)
    if not found:
        raise ToolError(f"não achei contato com o nome {query.strip()}")
    if len(found) > 1:
        raise ToolError(f"há mais de um contato com o nome {query.strip()}; diga o nome completo")
    return found[0]


def match_names(names: Iterable[str], query: str) -> list[str]:
    """Nomes de resultado de busca (de um app) iguais ao pedido; sem igual, os que o contêm."""
    needle = fold(query.strip())
    if not needle:
        raise ToolError("diga o nome do contato")
    pool = list(names)
    exact = [n for n in pool if fold(n) == needle]
    if exact:
        return exact
    return [n for n in pool if needle in fold(n)]
