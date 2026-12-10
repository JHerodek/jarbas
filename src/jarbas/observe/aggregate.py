"""Agregador de padrões: transforma eventos brutos em um resumo que pode ir ao motor.

O resumo só usa chaves seguras: nome do processo, nome da pasta observada, domínio, nome da
ação e a marca de mensagem. Nunca lê título de janela, caminho completo, consulta ou URL
completa. Quem gera o resumo não tem como vazar esses campos, porque eles nem são lidos.

Padrões: sequências repetidas (pares e trios de eventos seguidos), horários em que mais
acontece e frequência e tempo de uso por app, pasta e domínio.
"""

import re
from collections import Counter
from collections.abc import Iterable
from datetime import datetime
from typing import Any

from jarbas.storage.observe_repository import StoredEvent

TOP = 10
MIN_REPEATS = 2
_DOMAIN = re.compile(r"^[a-z0-9-]+(\.[a-z0-9-]+)+$")


def _folder_name(raw: str) -> str | None:
    """Nome da pasta, nunca caminho: descarta tudo que vem antes de uma barra."""
    name = re.split(r"[\\/]", raw)[-1].strip()
    return name or None


def _token(event: StoredEvent) -> str | None:
    """Chave segura de um evento, ou None se o evento não entra nos padrões."""
    detail = event.detail
    if event.source == "historico":
        if event.kind == "acao" and isinstance(detail.get("nome"), str):
            return f"acao:{detail['nome']}"
        if event.kind == "mensagem":
            return "mensagem"
        return None
    if event.source == "apps" and isinstance(detail.get("processo"), str):
        process = detail["processo"]
        return f"app:{process}" if process else None
    if event.source == "arquivos" and isinstance(detail.get("pasta"), str):
        folder = _folder_name(detail["pasta"])
        return f"pasta:{folder}" if folder else None
    if event.source == "navegador" and isinstance(detail.get("dominio"), str):
        host = detail["dominio"].lower()
        return f"dominio:{host}" if _DOMAIN.match(host) else None
    return None


def _top(counter: Counter[str]) -> dict[str, int]:
    return {key: count for key, count in counter.most_common(TOP)}


def _repeated_sequences(tokens: list[str]) -> list[dict[str, Any]]:
    """Pares e trios de eventos seguidos que aparecem pelo menos MIN_REPEATS vezes."""
    counts: Counter[tuple[str, ...]] = Counter()
    for size in (2, 3):
        for index in range(len(tokens) - size + 1):
            counts[tuple(tokens[index : index + size])] += 1
    repeated = [(seq, n) for seq, n in counts.items() if n >= MIN_REPEATS]
    repeated.sort(key=lambda item: (-item[1], -len(item[0]), item[0]))
    return [{"sequencia": list(seq), "vezes": n} for seq, n in repeated[:TOP]]


def summarize(events: Iterable[StoredEvent]) -> dict[str, Any]:
    """Resumo agregado do período: padrões, horários e frequências. Só dados seguros."""
    ordered = sorted(events, key=lambda e: e.occurred_at)
    frequency: dict[str, Counter[str]] = {
        "apps": Counter(),
        "pastas": Counter(),
        "dominios": Counter(),
        "acoes": Counter(),
    }
    time_per_app: Counter[str] = Counter()
    hours: Counter[int] = Counter()
    tokens: list[str] = []

    for event in ordered:
        token = _token(event)
        if token is None:
            continue
        tokens.append(token)
        hours[_local_hour(event.occurred_at)] += 1
        kind, _, key = token.partition(":")
        if kind == "app":
            frequency["apps"][key] += 1
            time_per_app[key] += round(event.duration_s or 0)
        elif kind == "pasta":
            frequency["pastas"][key] += 1
        elif kind == "dominio":
            frequency["dominios"][key] += 1
        elif kind == "acao":
            frequency["acoes"][key] += 1

    return {
        "periodo": _period(ordered),
        "eventos": len(tokens),
        "sequencias_repetidas": _repeated_sequences(tokens),
        "horarios": {
            str(h): n for h, n in sorted(hours.items(), key=lambda i: (-i[1], i[0]))[:TOP]
        },
        "frequencia": {name: _top(counter) for name, counter in frequency.items()},
        "tempo_por_app_s": _top(time_per_app),
    }


def _local_hour(moment: datetime) -> int:
    return moment.astimezone().hour


def _period(ordered: list[StoredEvent]) -> dict[str, str] | None:
    if not ordered:
        return None
    return {
        "inicio": ordered[0].occurred_at.astimezone().date().isoformat(),
        "fim": ordered[-1].occurred_at.astimezone().date().isoformat(),
    }
