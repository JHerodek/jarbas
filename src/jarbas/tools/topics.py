"""Ferramentas por assunto (F9-T06): manda à IA local só as ferramentas do tema do pedido.

A escolha é por palavras-chave, sem IA (script antes de LLM). Medido no notebook de
referência: a lista de ferramentas é metade do tempo da primeira rodada da IA local.
Pedido sem assunto reconhecido recebe todas as ferramentas, como antes. Ferramenta que
não está em nenhum assunto vai sempre, para uma ferramenta nova nunca sumir.

Spec: `specs/features/offline-mode/spec.md` (AC007).
"""

import re
import unicodedata
from collections.abc import Sequence

from jarbas.engines.base import ToolSpec

# Assunto → ferramentas. Uma ferramenta pode estar em mais de um assunto.
TOPIC_TOOLS: dict[str, frozenset[str]] = {
    "arquivos": frozenset(
        {
            "list_dir",
            "read_file",
            "write_file",
            "find_files",
            "search_text",
            "edit_file",
            "open_path",
            "find_documents",
        }
    ),
    "sistema": frozenset({"get_time", "open_app", "run_powershell", "run_script"}),
    "web": frozenset({"open_website", "media_play_pause", "close_browser", "office_online_find"}),
    "tela": frozenset({"type_text", "press_keys", "mouse_click", "mouse_scroll", "click_element"}),
    "email": frozenset({"send_email", "summarize_email"}),
    "teams": frozenset({"teams_call", "teams_hang_up", "summarize_teams"}),
    "whatsapp": frozenset({"whatsapp_send", "whatsapp_answer"}),
    "widgets": frozenset({"open_widget", "close_widget", "close_all_widgets"}),
}

# Assunto → começos de palavra (sem acento, minúsculas). "procur" pega procure/procura.
TOPIC_KEYWORDS: dict[str, tuple[str, ...]] = {
    "arquivos": (
        "arquivo",
        "pasta",
        "document",
        "procur",
        "busc",
        "ache",
        "acha",
        "encontr",
        "lei",
        "ler",
        "lista",
        "grav",
        "salv",
        "edit",
        "troqu",
        "substitu",
        "nota",
        "planilha",
        "word",
        "excel",
        "powerpoint",
        "pdf",
        "md",
        "txt",
        "docx",
        "xlsx",
    ),
    "sistema": (
        "hora",
        "app",
        "aplicativo",
        "programa",
        "powershell",
        "comando",
        "script",
        "rode",
        "rodar",
        "execut",
        "calculadora do windows",
        "bloco de notas",
    ),
    "web": (
        "site",
        "navegador",
        "youtube",
        "google",
        "pagina",
        "link",
        "http",
        "www",
        "music",
        "video",
        "paus",
        "play",
        "toc",
        "office online",
    ),
    "tela": (
        "digit",
        "escrev",
        "tecl",
        "apert",
        "atalho",
        "cliq",
        "cliqu",
        "mouse",
        "rol",
        "botao",
    ),
    "email": ("email", "e-mail", "outlook", "caixa de entrada", "mensagens"),
    "teams": ("teams", "lig", "chamada", "videochamada", "desligu"),
    "whatsapp": ("whatsapp", "zap", "mensagem", "atend", "recus"),
    "widgets": (
        "widget",
        "relogio",
        "calculadora",
        "pomodoro",
        "timer",
        "cronometr",
        "editor",
        "terminal",
        "painel",
    ),
}

_PATTERNS: dict[str, re.Pattern[str]] = {
    topic: re.compile(r"\b(" + "|".join(re.escape(word) for word in words) + ")")
    for topic, words in TOPIC_KEYWORDS.items()
}


def fold(text: str) -> str:
    """Minúsculas e sem acento, para comparar palavras em pt-BR."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def topics_for(text: str) -> set[str]:
    """Assuntos reconhecidos no pedido (vazio se nenhum)."""
    folded = fold(text)
    return {topic for topic, pattern in _PATTERNS.items() if pattern.search(folded)}


def select_tools(text: str, specs: Sequence[ToolSpec]) -> list[ToolSpec]:
    """Ferramentas do assunto do pedido; sem assunto reconhecido, todas."""
    topics = topics_for(text)
    if not topics:
        return list(specs)
    wanted = set().union(*(TOPIC_TOOLS[topic] for topic in topics))
    mapped = set().union(*TOPIC_TOOLS.values())
    return [spec for spec in specs if spec.name in wanted or spec.name not in mapped]
