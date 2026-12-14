"""Limpeza de texto de e-mail e chat antes de ir ao motor (ver rules/security.md).

Ordem: primeiro corta o histórico citado e a assinatura, depois troca endereços e
telefones por marcadores, e por fim limita o tamanho. Tudo é código: não há LLM aqui.
"""

from __future__ import annotations

import re

MARCADOR_CORTE = "[…]"

# Início de histórico citado ou encaminhado. O que vem depois é repetição, não conteúdo novo.
# Procura também no meio da linha: prévias do Outlook podem vir em uma linha só.
_HISTORICO = re.compile(
    r"(?:^|\s)(De:|Enviad[ao] em:|From:|Sent:|Em .{1,200}? escreveu:|On .{1,200}? wrote:"
    r"|-{2,}\s*(?:Mensagem original|Original Message|Forwarded message)"
    r"|Begin forwarded message)",
    re.IGNORECASE,
)

# Início de assinatura automática ou de rodapé.
_ASSINATURA = re.compile(
    r"(?:^|\s)(--(?=\s)|Enviado (?:do|pelo|pela|via|de) |Sent from my |_{5,})",
    re.IGNORECASE,
)

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_TELEFONE = re.compile(r"(?:\+?55[\s.-]?)?\(?\d{2}\)?[\s.-]?9?[\s.-]?\d{4}[\s.-]?\d{4}")
_ESPACOS = re.compile(r"[ \t]+")
_LINHAS_VAZIAS = re.compile(r"\n{3,}")


def retirar_historico(texto: str) -> str:
    """Corta o texto no primeiro marcador de histórico ou assinatura e apaga citações (`>`)."""
    if not texto:
        return ""
    cortes = [m.start() for m in (_HISTORICO.search(texto), _ASSINATURA.search(texto)) if m]
    if cortes:
        texto = texto[: min(cortes)].rstrip() + "\n" + MARCADOR_CORTE
    linhas = [linha for linha in texto.splitlines() if not linha.lstrip().startswith(">")]
    return "\n".join(linhas).strip()


def encurtar_contatos(texto: str) -> str:
    """Troca endereços de e-mail e telefones por marcadores genéricos."""
    texto = _EMAIL.sub("[e-mail]", texto)
    return _TELEFONE.sub("[telefone]", texto)


def preparar_para_motor(texto: str, *, limite: int = 600) -> str:
    """Texto pronto para o motor: sem histórico, assinatura, contatos completos ou excesso."""
    limpo = encurtar_contatos(retirar_historico(texto))
    limpo = _LINHAS_VAZIAS.sub("\n\n", _ESPACOS.sub(" ", limpo)).strip()
    if len(limpo) > limite:
        limpo = limpo[: limite - 1].rstrip() + "…"
    return limpo
