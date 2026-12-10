"""Sugestões de automação sob pedido (F7-T08).

O motor recebe só o resumo agregado de `summarize`, sem ferramentas: sugerir não ganha poder
novo. Um pedido "criar automação" gera um rascunho na F6, desativado e não aprovado, que só
roda depois de o usuário aprovar na tela de automações.
"""

import json
from typing import Any

from jarbas.automations.model import (
    Automation,
    AutomationError,
    AutomationRepository,
    EngineStep,
    WeeklySchedule,
)
from jarbas.engines.base import Done, Engine, Message, TextDelta

SUGGEST_INSTRUCTION = (
    "Com base só no resumo de uso abaixo, sugira até três automações úteis para esta pessoa. "
    "Responda em português do Brasil, em frases curtas, uma sugestão por linha. "
    "Não peça dados extras e não invente informação que não esteja no resumo."
)
NAME_LIMIT = 60
# Rascunho padrão: segunda às 8h, o mesmo horário do exemplo da F6. Escolha minha, ajustável.
DRAFT_SCHEDULE = WeeklySchedule(weekdays=(1,), times=("08:00",))


async def suggest(engine: Engine, summary: dict[str, Any]) -> str:
    """Pede ao motor sugestões a partir do resumo. Não envia nenhum outro dado."""
    payload = json.dumps(summary, ensure_ascii=False, sort_keys=True)
    messages = [Message(role="user", content=f"{SUGGEST_INSTRUCTION}\n\nResumo:\n{payload}")]
    parts: list[str] = []
    async for event in engine.reply(messages, []):
        if isinstance(event, TextDelta):
            parts.append(event.text)
        elif isinstance(event, Done):
            break
    return "".join(parts).strip()


def draft_from_suggestion(repo: AutomationRepository, suggestion: str) -> Automation:
    """Cria um rascunho desativado e sem aprovação: não roda até o usuário aprovar."""
    if not suggestion.strip():
        raise AutomationError("não há sugestão para criar o rascunho")
    first_line = suggestion.strip().splitlines()[0]
    name = first_line.strip(" -*•.")[:NAME_LIMIT] or "Automação sugerida"
    automation = repo.create(name, (EngineStep(prompt=suggestion),), DRAFT_SCHEDULE)
    return repo.set_active(automation.id, False)
