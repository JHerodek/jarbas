"""Busca de contatos por nome ou apelido, usada pelo Outlook, pelo Teams e pelo WhatsApp.

Cada app tem a sua lista de contatos: o Outlook vem do COM; Teams e WhatsApp mostram os
resultados na própria busca. Aqui só se compara o nome, sem acento nem maiúscula.

O endereço (e-mail, telefone) fica no `Contact` e nunca volta ao motor: as ferramentas devolvem
só o nome de exibição.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from jarbas.tools.desktop_open import fold_text
from jarbas.tools.registry import ToolError

# Escolhe um contato entre vários: recebe os nomes, devolve o índice escolhido ou None.
# Na aplicação, a tela mostra a lista e espera o usuário; nos testes é uma função simples.
Chooser = Callable[[list[str]], int | None]


@dataclass(frozen=True)
class Contact:
    name: str
    alias: str = ""
    address: str = ""


def match_contacts(query: str, contacts: Sequence[Contact]) -> list[Contact]:
    """Contatos cujo nome ou apelido contém o texto. Nome exato vence os parciais."""
    wanted = fold_text(query)
    if not wanted:
        return []
    exact = [c for c in contacts if wanted in {fold_text(c.name), fold_text(c.alias)}]
    if exact:
        return exact
    return [c for c in contacts if wanted in fold_text(c.name) or wanted in fold_text(c.alias)]


def resolve_contact(query: str, contacts: Sequence[Contact], chooser: Chooser | None) -> Contact:
    """Um contato para o texto dado. Vários: pede escolha; sem escolha, recusa."""
    matches = match_contacts(query, contacts)
    if not matches:
        raise ToolError(f"não encontrei contato: {query}")
    if len(matches) == 1:
        return matches[0]
    names = [c.name for c in matches]
    index = chooser(names) if chooser is not None else None
    if index is None or not 0 <= index < len(matches):
        raise ToolError(f"mais de um contato: {', '.join(names)}; diga o nome completo")
    return matches[index]
