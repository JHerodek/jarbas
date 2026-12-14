"""Limpeza de texto de e-mail e chat antes de ir ao motor (ver rules/security.md).

Ordem: primeiro corta o histórico citado e a assinatura, depois troca endereços e
telefones por marcadores, e por fim limita o tamanho. Tudo é código: não há LLM aqui.
"""

from __future__ import annotations

import re

MARCADOR_CORTE = "[…]"

# Início de histórico citado ou encaminhado. O que vem depois é repetição, não conteúdo novo.
# No começo de uma linha basta o marcador. No meio da linha (prévias do Outlook vêm em uma
# linha só) exige-se mais contexto, para que um " de:" comum do português não corte o texto.
_HISTORICO = re.compile(
    r"^[ \t]*(?:De:|Enviad[ao] em:|From:|Sent:|Em .{1,200}? escreveu:|On .{1,200}? wrote:"
    r"|-{2,}\s*(?:Mensagem original|Original Message|Forwarded message)"
    r"|Begin forwarded message)"
    r"|\s(?:De|From):\s.{1,200}?\s(?:Enviad[ao] em|Sent):"
    r"|\s(?:Em .{1,200}? escreveu:|On .{1,200}? wrote:"
    r"|-{2,}\s*(?:Mensagem original|Original Message|Forwarded message)"
    r"|Begin forwarded message)",
    re.IGNORECASE | re.MULTILINE,
)

# Início de assinatura automática ou de rodapé. "Enviado de ..." só abre linha: no meio do
# texto é frase comum ("Enviado de São Paulo").
_ASSINATURA = re.compile(
    r"^[ \t]*(?:--(?=\s|$)|Enviado (?:do|pelo|pela|via|de) |Sent from my |_{5,})"
    r"|\s(?:Enviado (?:do|da|pelo|pela) (?:meu|minha) |Enviado via |Sent from my |_{5,})",
    re.IGNORECASE | re.MULTILINE,
)

# ` -- ` no meio da linha: assinatura só se o que sobra é curto (nome e cargo), sem pontuação final.
_TRACO_DUPLO = re.compile(r"\s--(?=\s)")
MAX_PALAVRAS_ASSINATURA = 4


def _corte_traco_duplo(texto: str) -> int | None:
    for achado in _TRACO_DUPLO.finditer(texto):
        resto = texto[achado.end() :].split()
        if (
            1 <= len(resto) <= MAX_PALAVRAS_ASSINATURA
            and "--" not in resto
            and resto[-1][-1] not in ".!?…"
        ):
            return achado.start()
    return None


_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_TELEFONE = re.compile(
    r"(?<!\d)(?:\+?55[\s.-]?)?\(?\d{2}\)?[\s.-]?9?[\s.-]?\d{4}[\s.-]?\d{4}(?!\d)"
)
_ESPACOS = re.compile(r"[ \t]+")
_LINHAS_VAZIAS = re.compile(r"\n{3,}")


def retirar_historico(texto: str) -> str:
    """Corta o texto no primeiro marcador de histórico ou assinatura e apaga citações (`>`)."""
    if not texto:
        return ""
    cortes = [m.start() for m in (_HISTORICO.search(texto), _ASSINATURA.search(texto)) if m]
    traco = _corte_traco_duplo(texto)
    if traco is not None:
        cortes.append(traco)
    if cortes:
        texto = texto[: min(cortes)].rstrip() + "\n" + MARCADOR_CORTE
    linhas = [linha for linha in texto.splitlines() if not linha.lstrip().startswith(">")]
    return "\n".join(linhas).strip()


_CNPJ = re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b")
_CPF = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")


def encurtar_contatos(texto: str) -> str:
    """Troca CPF, CNPJ, endereços de e-mail e telefones por marcadores genéricos."""
    texto = _CNPJ.sub("[CNPJ]", texto)
    texto = _CPF.sub("[CPF]", texto)
    texto = _EMAIL.sub("[e-mail]", texto)
    return _TELEFONE.sub("[telefone]", texto)


def neutralizar(texto: str) -> str:
    """Troca `<` e `>` para que o conteúdo não feche o bloco `<dados>` do prompt."""
    return texto.replace("<", "‹").replace(">", "›")


def campo_curto(texto: str, *, limite: int, sinais: bool = True) -> str:
    """Campo de uma linha (assunto, título, nome): inteiro, sem corte de histórico ou assinatura.

    Troca contatos por marcadores. Com `sinais`, também neutraliza `<` e `>` (para o motor); o
    texto que só o usuário vê (agenda) passa com `sinais=False`.
    """
    limpo = encurtar_contatos(" ".join(texto.split()))
    if sinais:
        limpo = neutralizar(limpo)
    if len(limpo) > limite:
        limpo = limpo[: limite - 1].rstrip() + "…"
    return limpo


def preparar_para_motor(texto: str, *, limite: int = 600) -> str:
    """Texto pronto para o motor: sem histórico, assinatura, contatos completos ou excesso."""
    limpo = neutralizar(encurtar_contatos(retirar_historico(texto)))
    limpo = _LINHAS_VAZIAS.sub("\n\n", _ESPACOS.sub(" ", limpo)).strip()
    if len(limpo) > limite:
        limpo = limpo[: limite - 1].rstrip() + "…"
    return limpo
