"""Motor local (offline) pelo Foundry Local, na API compatível com a OpenAI (F9-T13).

O Jarbas só fala com o servidor em `localhost`. O endereço vem da configuração ou da saída
de `foundry status`; o nome da variante do modelo vem de `foundry model load`. O laço de
chamadas de ferramenta é feito aqui, com as mesmas ferramentas do registro dos outros
motores. Nenhum dado sai do PC por este motor.

Spec: `specs/features/foundry-local/spec.md`.
"""

import asyncio
import json
import re
import shutil
import subprocess
import time
from collections.abc import AsyncIterator, Callable, Sequence
from dataclasses import dataclass
from typing import Any

import httpx

from jarbas.config import DEFAULT_LOCAL_HISTORY_MESSAGES, DEFAULT_LOCAL_MODEL, validate_local_url
from jarbas.engines.base import (
    Done,
    EngineEvent,
    EngineUnavailable,
    Message,
    TextDelta,
    ToolSpec,
)
from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.topics import select_tools

# Limite de rodadas de ferramenta numa única resposta, para não entrar em laço.
MAX_TOOL_ROUNDS = 10
# 400 tokens a ~8 tokens/s: pior caso ~50 s no notebook de referência (F9-T15).
MAX_TOKENS = 400
ERROR_PREFIX = "erro:"
# Na segunda rodada com erro de ferramenta, a próxima vai sem ferramentas para explicar (F9-T07).
MAX_FAILED_ROUNDS = 2
TEMPERATURE = 0.2
REQUEST_TIMEOUT_SECONDS = 180.0
CLI_TIMEOUT_SECONDS = 300.0
NO_THINK = "/no_think"
_LOCAL_URL = re.compile(r"http://(?:127\.0\.0\.1|localhost):\d{1,5}")
_VARIANT = re.compile(r"variant '([^']+)'")
_THINK_BLOCK = re.compile(r"<think>.*?(</think>|$)", re.DOTALL)

NOT_INSTALLED = "Foundry Local não encontrado: instale com `winget install Microsoft.FoundryLocal`"
OFFLINE = "Foundry Local fora do ar: rode `foundry status` e tente de novo"
EMPTY_ANSWER = "a IA local não conseguiu responder (resposta vazia); tente reformular o pedido"
# Freio de laço: modelos pequenos às vezes repetem a mesma chamada sem parar.
REPEATED_CALL = "Esta chamada já foi feita; o resultado está acima. Não repita."
ANSWER_NOW = (
    "Responda agora ao meu pedido com base nos resultados das ferramentas acima, "
    "sem chamar ferramentas."
)

# (argumentos) → saída do comando. Injetável nos testes: nunca roda o Foundry real.
CliRunner = Callable[[list[str]], str]


def run_foundry(args: list[str]) -> str:
    """Roda o CLI do Foundry com argumentos fixos e devolve stdout + stderr."""
    exe = shutil.which("foundry")
    if exe is None:
        raise EngineUnavailable(NOT_INSTALLED)
    # Sem janela de console piscando no Windows.
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        completed = subprocess.run(
            [exe, *args],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=CLI_TIMEOUT_SECONDS,
            shell=False,
            check=False,
            creationflags=flags,
        )
    except subprocess.TimeoutExpired as exc:
        raise EngineUnavailable(f"o Foundry Local não respondeu a `foundry {args[0]}`") from exc
    return completed.stdout + completed.stderr


def find_local_url(output: str) -> str | None:
    """Primeiro endereço local (127.0.0.1 ou localhost) na saída do CLI."""
    match = _LOCAL_URL.search(output)
    return match.group(0) if match else None


def find_variant(output: str) -> str | None:
    """Nome da variante carregada (ex.: qwen3-4b-generic-gpu:2) na saída de `model load`."""
    match = _VARIANT.search(output)
    return match.group(1) if match else None


def strip_thinking(text: str) -> str:
    return _THINK_BLOCK.sub("", text).strip()


@dataclass(frozen=True)
class ProbeResult:
    """Uma rodada medida pelo script de F9-T02. Nenhuma ferramenta é executada."""

    # Nome da primeira ferramenta pedida pelo modelo; vazio se ele respondeu em texto.
    tool: str
    args: dict[str, Any]
    seconds: float
    prompt_tokens: int
    completion_tokens: int


class LocalEngine:
    """Implementa `Engine` com o Foundry Local e chamadas de ferramenta no formato OpenAI."""

    # Id interno mantido (configuração e seletor); a tela mostra "IA local".
    name = "gemma"

    def __init__(
        self,
        system_prompt: str,
        registry: ToolRegistry,
        model: str = DEFAULT_LOCAL_MODEL,
        url: str = "",
        cli: CliRunner = run_foundry,
        client: httpx.AsyncClient | None = None,
        history_messages: int = DEFAULT_LOCAL_HISTORY_MESSAGES,
    ) -> None:
        self.system_prompt = system_prompt
        self.registry = registry
        self.model = model
        self.url = validate_local_url(url)
        # Só as últimas mensagens da conversa vão ao modelo (F9-T04): contexto curto e rápido.
        self.history_messages = history_messages
        self._cli = cli
        self._client = client
        self._base_url: str | None = None
        self._model_id: str | None = None
        self._lock = asyncio.Lock()

    def configure(self, model: str, url: str = "") -> None:
        """Atualiza modelo e endereço (vindos das configurações)."""
        self.url = validate_local_url(url)
        self.model = model
        self._base_url = None
        self._model_id = None

    async def warm_up(self) -> None:
        """Descobre o servidor e carrega o modelo antes do primeiro pedido."""
        await self._ensure_ready()

    async def _ensure_ready(self) -> tuple[str, str]:
        async with self._lock:
            if self._base_url is None:
                self._base_url = self.url or await self._discover()
            if self._model_id is None:
                output = await asyncio.to_thread(self._cli, ["model", "load", self.model])
                if "error" in output.lower() and find_variant(output) is None:
                    raise EngineUnavailable(
                        f"não consegui carregar {self.model!r} no Foundry Local; "
                        f"rode `foundry model download {self.model}`"
                    )
                self._model_id = find_variant(output) or self.model
            return self._base_url, self._model_id

    async def _discover(self) -> str:
        url = find_local_url(await asyncio.to_thread(self._cli, ["status"]))
        if url is None:
            raise EngineUnavailable(OFFLINE)
        return url

    def _forget_server(self) -> None:
        # A porta pode mudar quando o serviço reinicia: descobre de novo na próxima vez.
        self._base_url = None
        self._model_id = None

    async def reply(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
    ) -> AsyncIterator[EngineEvent]:
        # `tools` não é usado: o motor recebe o registro do Jarbas na construção.
        if not messages:
            raise ValueError("a conversa precisa de ao menos uma mensagem")
        recent = list(messages)[-self.history_messages :]
        history: list[dict[str, Any]] = [
            {"role": "system", "content": self.system_prompt},
            *({"role": m.role, "content": m.content} for m in recent),
        ]
        # Qwen3: a chave vale por turno, e o resultado de ferramenta abre um turno novo.
        suffix = f" {NO_THINK}" if "qwen3" in self.model.lower() else ""
        if suffix:
            _add_no_think(history)
        # Só as ferramentas do assunto do pedido: a lista é metade do tempo da rodada (F9-T06).
        tool_defs = self._tool_defs(messages[-1].content)
        done_calls: set[str] = set()
        answer_now = False
        failed_rounds = 0

        for _ in range(MAX_TOOL_ROUNDS):
            message = await self._round(history, [] if answer_now else tool_defs)
            text = strip_thinking(str(message.get("content") or ""))
            calls = [] if answer_now else message.get("tool_calls") or []
            if text:
                yield TextDelta(text)
            if not calls:
                if not text:
                    raise EngineUnavailable(EMPTY_ANSWER)
                yield Done()
                return

            history.append({"role": "assistant", "content": text, "tool_calls": calls})
            all_ok = True
            for call in calls:
                function = call.get("function") or {}
                name = str(function.get("name") or "")
                raw_args = function.get("arguments")
                key = f"{name}:{_canonical(raw_args)}"
                if key in done_calls:
                    result = REPEATED_CALL
                    answer_now = True
                else:
                    done_calls.add(key)
                    result = await self._run_call(name, raw_args)
                    all_ok = all_ok and not result.startswith(ERROR_PREFIX)
                # O nome da ferramenta no resultado: sem ele o modelo se confunde (medido).
                history.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id", ""),
                        "name": name,
                        "content": result + suffix,
                    }
                )
            # Modelo pequeno inventa "próximos passos": com tudo certo, a próxima rodada vai
            # sem ferramentas e pede a resposta (F9-T15). Com erro, ele pode tentar de novo,
            # até a segunda rodada com erro (F9-T07).
            if not all_ok:
                failed_rounds += 1
            answer_now = answer_now or all_ok or failed_rounds >= MAX_FAILED_ROUNDS
            if answer_now:
                history.append({"role": "user", "content": ANSWER_NOW + suffix})

        raise EngineUnavailable("a IA local passou do limite de chamadas de ferramenta")

    async def probe(self, request: str) -> ProbeResult:
        """Uma rodada com o pedido, sem executar ferramenta (medição do script, F9-T02)."""
        # Carregar o modelo fica fora da medição: o tempo é só da rodada.
        await self._ensure_ready()
        history: list[dict[str, Any]] = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": request},
        ]
        if "qwen3" in self.model.lower():
            _add_no_think(history)
        started = time.perf_counter()
        body = await self._post(history, self._tool_defs(request))
        seconds = time.perf_counter() - started
        message = _message_of(body)
        calls = message.get("tool_calls") or []
        tool, args = "", {}
        if calls:
            function = calls[0].get("function") or {}
            tool = str(function.get("name") or "")
            args = _parsed_args(function.get("arguments"))
        usage = body.get("usage") or {}
        return ProbeResult(
            tool=tool,
            args=args,
            seconds=seconds,
            prompt_tokens=_token_count(usage, "prompt_tokens"),
            completion_tokens=_token_count(usage, "completion_tokens"),
        )

    async def _round(
        self, history: list[dict[str, Any]], tool_defs: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """Uma chamada ao servidor: devolve a mensagem do assistente."""
        return _message_of(await self._post(history, tool_defs))

    async def _post(
        self, history: list[dict[str, Any]], tool_defs: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """Uma chamada ao servidor: devolve a resposta inteira, com `usage`."""
        base_url, model_id = await self._ensure_ready()
        payload: dict[str, Any] = {
            "model": model_id,
            "messages": history,
            "temperature": TEMPERATURE,
            "max_tokens": MAX_TOKENS,
            "stream": False,
        }
        if tool_defs:
            payload["tools"] = tool_defs
        client = self._client or httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS)
        try:
            response = await client.post(f"{base_url}/v1/chat/completions", json=payload)
        except httpx.TransportError as exc:
            self._forget_server()
            raise EngineUnavailable(OFFLINE) from exc
        finally:
            if self._client is None:
                await client.aclose()
        if response.status_code >= 400:
            if "not found" in response.text.lower():
                self._model_id = None
                raise EngineUnavailable(
                    f"modelo {self.model!r} não está no Foundry Local; "
                    f"rode `foundry model download {self.model}`"
                )
            raise EngineUnavailable(
                f"o Foundry Local recusou a resposta (código {response.status_code})"
            )
        try:
            body = response.json()
        except ValueError as exc:
            raise EngineUnavailable("resposta inesperada do Foundry Local") from exc
        if not isinstance(body, dict):
            raise EngineUnavailable("resposta inesperada do Foundry Local")
        return body

    def _tool_defs(self, request: str) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": spec.name,
                    "description": spec.description,
                    "parameters": spec.parameters,
                },
            }
            for spec in select_tools(request, self.registry.specs())
        ]

    async def _run_call(self, name: str, raw_args: object) -> str:
        """Executa uma chamada pelo registro e devolve o texto do resultado ao modelo."""
        try:
            args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args or {}
        except json.JSONDecodeError:
            return f"{ERROR_PREFIX} argumentos não são JSON válido"
        if not isinstance(args, dict):
            return f"{ERROR_PREFIX} argumentos devem ser um objeto JSON"
        try:
            return str(await self.registry.acall(name, args))
        except ToolError as exc:
            return f"{ERROR_PREFIX} {exc}"


def _message_of(body: dict[str, Any]) -> dict[str, Any]:
    """Mensagem do assistente numa resposta do servidor (`choices[0].message`)."""
    try:
        message = body["choices"][0]["message"]
    except (KeyError, IndexError, TypeError) as exc:
        raise EngineUnavailable("resposta inesperada do Foundry Local") from exc
    if not isinstance(message, dict):
        raise EngineUnavailable("resposta inesperada do Foundry Local")
    return message


def _parsed_args(raw_args: object) -> dict[str, Any]:
    """Argumentos de uma chamada como dicionário; o que não for objeto JSON vira vazio."""
    try:
        args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
    except json.JSONDecodeError:
        return {}
    return args if isinstance(args, dict) else {}


def _token_count(usage: object, key: str) -> int:
    """Contagem de tokens de `usage`; 0 se faltar ou não for número inteiro."""
    value = usage.get(key) if isinstance(usage, dict) else None
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _canonical(raw_args: object) -> str:
    """Argumentos em forma estável, para comparar chamadas repetidas."""
    try:
        parsed = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
        return json.dumps(parsed, sort_keys=True, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(raw_args)


def _add_no_think(history: list[dict[str, Any]]) -> None:
    """Desliga o raciocínio do Qwen3: a chave vale na última mensagem do usuário."""
    for message in reversed(history):
        if message["role"] == "user":
            if not str(message["content"]).rstrip().endswith(NO_THINK):
                message["content"] = f"{message['content']} {NO_THINK}"
            return
