"""Comandos de voz: frases da tabela viram chamadas ao registro de ferramentas, sem motor.

Lista fechada. Uma frase só aciona uma ferramenta se bater com um padrão desta tabela; o resto
vai ao motor como conversa comum. Texto transcrito nunca vira shell: a ferramenta é chamada pelo
registro com argumentos validados, e o módulo não importa `subprocess`, `os` nem `eval`.

Ações irreversíveis (gravar arquivo, rodar script) não executam na hora: esperam um "sim" dado
na tela ou falado, por até 30 segundos. Qualquer outra frase cancela a confirmação pendente.
"""

import asyncio
import re
import time
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from jarbas.tools.registry import ToolError, ToolRegistry

CONFIRM_SECONDS = 30.0
SPOKEN_LIMIT = 200  # caracteres de um texto lido em voz alta; o resto vai ao chat
REFUSAL = "Lamento, essa ação não está entre as que posso executar."
NOT_HEARD = "Não entendi. Pode repetir?"
FAILED = "Não consegui fazer isso agora."
# Mensagens do registro que significam "fora da configuração", não falha técnica.
_REFUSAL_MARKERS = (
    "não permitido",
    "fora das pastas permitidas",
    "não cadastrado",
    "nenhuma pasta permitida",
)
# Caracteres de shell: se aparecem, a frase não é comando.
SHELL_CHARS = frozenset(";|&`$<>\n\r")
YES = "sim"
NO = "nao"


@dataclass(frozen=True)
class Reply:
    """Resposta feita pela tabela, sem motor. `spoken` é falada; `shown` vai ao chat."""

    spoken: str
    shown: str = ""


@dataclass(frozen=True)
class ToEngine:
    """Frase fora da tabela: vai ao motor ativo como mensagem de chat comum."""

    text: str


Routed = Reply | ToEngine


@dataclass
class _Pending:
    tool: str
    args: dict[str, Any]
    prompt: str
    expires_at: float


@dataclass(frozen=True)
class _Rule:
    pattern: re.Pattern[str]
    tool: str
    build: Callable[[re.Match[str]], dict[str, Any]]
    confirm: bool = False


def _pattern(source: str) -> re.Pattern[str]:
    return re.compile(source, re.IGNORECASE)


# Widgets do painel por voz. Nomes falados sem acento, como saem de `_plain`.
_WIDGET_WORDS = r"rel[oó]gio|calculadora|pomodoro"
_CLOSE_WORDS = r"rel[oó]gio|calculadora|pomodoro|terminal|editor markdown"
_WIDGET_NAMES = {
    "relogio": "relogio",
    "calculadora": "calculadora",
    "pomodoro": "pomodoro",
    "terminal": "terminal",
    "editor markdown": "editor-markdown",
}
# Ferramentas de painel rodam direto na thread da interface (o painel é Qt), não em worker.
UI_TOOLS = frozenset({"open_widget", "close_widget", "close_all_widgets"})


def _widget_name(spoken: str) -> str:
    plain = _plain(spoken)
    return _WIDGET_NAMES.get(plain, plain)


def _rules() -> list[_Rule]:
    # Padrões com acento tolerante (ê/ã) e sem distinção de maiúsculas. Os argumentos vêm do
    # texto original, assim nomes de arquivo com acento continuam exatos.
    return [
        _Rule(_pattern(r"que horas s[aã]o|me diz a hora"), "get_time", lambda m: {}),
        _Rule(
            _pattern(rf"abr[ea] o ({_WIDGET_WORDS})"),
            "open_widget",
            lambda m: {"name": _widget_name(m.group(1))},
        ),
        _Rule(
            _pattern(rf"fech[ae] o ({_CLOSE_WORDS})"),
            "close_widget",
            lambda m: {"name": _widget_name(m.group(1))},
        ),
        _Rule(_pattern(r"fech[ae] todos os widgets"), "close_all_widgets", lambda m: {}),
        _Rule(_pattern(r"abre o (.+)"), "open_app", lambda m: {"name": m.group(1).strip()}),
        # Sites por apelido (site_aliases) ou endereço http(s); "abre o ..." continua sendo app.
        _Rule(
            _pattern(r"abr[ea] o (.+)"),
            "open_website",
            lambda m: {"site": m.group(1).strip()},
        ),
        # Controle do navegador e do vídeo: sem motor.
        _Rule(_pattern(r"play|pausa|pause"), "media_play_pause", lambda m: {}),
        _Rule(_pattern(r"fech[ae] o navegador"), "close_browser", lambda m: {}),
        # Ações que mexem em app de comunicação: sempre pedem o sim falado.
        _Rule(
            _pattern(r"encerr[ae] a liga[cç][aã]o"),
            "teams_hang_up",
            lambda m: {},
            confirm=True,
        ),
        _Rule(
            _pattern(r"atend[ea] o whatsapp"),
            "whatsapp_answer",
            lambda m: {"accept": True},
            confirm=True,
        ),
        _Rule(
            _pattern(r"recus[ae] o whatsapp"),
            "whatsapp_answer",
            lambda m: {"accept": False},
            confirm=True,
        ),
        _Rule(
            _pattern(r"lista a pasta (.+)"),
            "list_dir",
            lambda m: {"path": m.group(1).strip()},
        ),
        _Rule(
            _pattern(r"l[eê] o arquivo (.+)"),
            "read_file",
            lambda m: {"path": m.group(1).strip()},
        ),
        _Rule(
            _pattern(r"grava (.+?) no arquivo (.+)"),
            "write_file",
            lambda m: {"content": m.group(1).strip(), "path": m.group(2).strip()},
            confirm=True,
        ),
        _Rule(
            _pattern(r"roda o script (.+)"),
            "run_script",
            lambda m: {"name": m.group(1).strip()},
            confirm=True,
        ),
    ]


def _plain(text: str) -> str:
    """Minúsculas, sem acento e sem pontuação das pontas: só para reconhecer sim e não."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    without_marks = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return without_marks.strip(" .!?,")


def _confirmation_prompt(tool: str, args: dict[str, Any]) -> str:
    if tool == "write_file":
        return f"Confirma gravar em {args['path']}? Diga sim ou não."
    if tool == "run_script":
        return f"Confirma executar o script {args['name']}? Diga sim ou não."
    if tool == "teams_hang_up":
        return "Confirma encerrar a ligação do Teams? Diga sim ou não."
    if tool == "whatsapp_answer":
        acao = "atender" if args.get("accept") else "recusar"
        return f"Confirma {acao} a chamada do WhatsApp? Diga sim ou não."
    return f"Confirma {tool}? Diga sim ou não."


class VoiceRouter:
    """Decide o que cada frase transcrita faz. Usa o registro de ferramentas, nunca o shell."""

    def __init__(
        self,
        registry: ToolRegistry,
        clock: Callable[[], float] = time.monotonic,
        on_request: Callable[[], None] | None = None,
    ) -> None:
        self._registry = registry
        self._clock = clock
        # Chamado a cada frase nova: o app limpa a rodada de conteúdo externo e a parada.
        self._on_request = on_request
        self._rules = _rules()
        self._tools = {spec.name for spec in registry.specs()}
        self._pending: _Pending | None = None

    @property
    def pending_prompt(self) -> str:
        """Pergunta de confirmação em aberto (vazia quando não há nenhuma)."""
        if self._pending is None or self._clock() > self._pending.expires_at:
            return ""
        return self._pending.prompt

    async def route(self, text: str) -> Routed:
        """Uma frase transcrita → resposta da tabela ou texto para o motor."""
        raw = text.strip()
        if not raw:
            return Reply(spoken=NOT_HEARD)
        if self._on_request is not None:
            self._on_request()

        plain = _plain(raw)
        if plain == YES:
            return await self.confirm()
        if plain == NO:
            return self.cancel()

        # Qualquer outra frase cancela a confirmação pendente.
        self._pending = None
        if any(ch in SHELL_CHARS for ch in raw):
            return ToEngine(raw)

        cleaned = raw.rstrip(" .!?")
        for rule in self._rules:
            # Regra de ferramenta que não está no registro (ex.: widgets sem painel) não se aplica.
            if rule.tool not in self._tools:
                continue
            match = rule.pattern.fullmatch(cleaned)
            if match is None:
                continue
            args = rule.build(match)
            if rule.confirm:
                self._pending = _Pending(
                    tool=rule.tool,
                    args=args,
                    prompt=_confirmation_prompt(rule.tool, args),
                    expires_at=self._clock() + CONFIRM_SECONDS,
                )
                return Reply(spoken=self._pending.prompt)
            return await self._run(rule.tool, args)
        return ToEngine(raw)

    async def confirm(self) -> Reply:
        """Confirma a ação pendente (sim na tela ou falado). Sem pendência, não faz nada."""
        pending = self._pending
        self._pending = None
        if pending is None or self._clock() > pending.expires_at:
            return Reply(spoken="")
        return await self._run(pending.tool, pending.args, confirmed=True)

    def cancel(self) -> Reply:
        """Cancela a ação pendente (não na tela ou falado). Sem pendência, não faz nada."""
        if self._pending is None:
            return Reply(spoken="")
        self._pending = None
        return Reply(spoken="Cancelado.")

    async def _run(self, tool: str, args: dict[str, Any], confirmed: bool = False) -> Reply:
        # `run_script` pode levar até o tempo limite: fora da thread da interface.
        # Confirmada por voz, a ação de tela que pede sim (ex.: encerrar a ligação) roda direto.
        run = self._registry.call_confirmed if confirmed else self._registry.call
        try:
            if tool in UI_TOOLS:
                result = run(tool, args)
            else:
                result = await asyncio.to_thread(run, tool, args)
        except ToolError as exc:
            if any(marker in str(exc) for marker in _REFUSAL_MARKERS):
                return Reply(spoken=REFUSAL)
            return Reply(spoken=FAILED)
        return _reply_for(tool, result)


def _reply_for(tool: str, result: Any) -> Reply:
    if tool in UI_TOOLS:
        return Reply(spoken=str(result))
    if tool == "get_time":
        return Reply(spoken=f"São {str(result).replace(':', 'h')}.")
    if tool == "list_dir":
        names = list(result)
        return Reply(spoken=f"A pasta tem {len(names)} itens.", shown="\n".join(names))
    if tool == "read_file":
        text = str(result)
        spoken = text if len(text) <= SPOKEN_LIMIT else text[:SPOKEN_LIMIT].rsplit(" ", 1)[0]
        if len(text) > len(spoken):
            spoken += "… O resto está no chat."
        return Reply(spoken=spoken or "O arquivo está vazio.", shown=text)
    if tool == "run_script":
        output = str(result)
        code = output.split("\n", 1)[0].replace("código ", "")
        return Reply(spoken=f"O script terminou com código {code}.", shown=output)
    return Reply(spoken=str(result))
