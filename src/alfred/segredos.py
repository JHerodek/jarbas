"""Remove segredos e o nome do usuário de textos que vão para log ou para o usuário.

Sem dependências do resto do Alfred, para qualquer módulo poder usar sem importar em círculo.
"""

from __future__ import annotations

import re
import traceback

# Cada par: o que procurar e o que escrever no lugar. A ordem importa pouco; nenhum se sobrepõe.
_SEGREDOS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"AIza[0-9A-Za-z_\-]{4,}"), "[chave]"),
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}"), "[chave]"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=\-]{8,}"), r"\1[oculto]"),
    (
        re.compile(
            r"(?i)((?:api[_-]?key|x-goog-api-key|key|token|secret|password|senha|authorization)"
            r"[\"'\s:=]+)[^\s\"',&}]+"
        ),
        r"\1[oculto]",
    ),
    (re.compile(r"(?i)([A-Z]:[\\/]+Users[\\/]+)[^\\/\s\"']+"), r"\1<usuario>"),
    (re.compile(r"(/(?:home|Users)/)[^/\s\"']+"), r"\1<usuario>"),
    # Número de telefone do WhatsApp (JID): 5511999998888@s.whatsapp.net, 123:4@lid, ...@g.us.
    (re.compile(r"\b\d{6,}(?::\d+)?(@(?:s\.whatsapp\.net|lid|g\.us))"), r"<numero>\1"),
)


def ocultar_segredos(texto: str) -> str:
    """Troca chaves de API, tokens, números de telefone e o nome do usuário por marcadores."""
    for padrao, troca in _SEGREDOS:
        texto = padrao.sub(troca, texto)
    return texto


def texto_da_excecao(erro: BaseException) -> str:
    """A exceção com o traceback, já sem segredos (a mensagem do Google pode citar a chave)."""
    return ocultar_segredos("".join(traceback.format_exception(erro)))
