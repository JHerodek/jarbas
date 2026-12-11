"""Comparação de texto sem acento nem maiúscula (nomes de arquivo, apelidos e contatos)."""

import unicodedata


def fold(text: str) -> str:
    """Tira acentos e põe em minúsculas: 'Relatório' e 'relatorio' viram a mesma chave."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).casefold()
