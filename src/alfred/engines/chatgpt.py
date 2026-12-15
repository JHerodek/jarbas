"""Motor ChatGPT: a API Responses da OpenAI com o token do plano do usuário (ou chave de API).

Segue as regras do preview em https://developers.openai.com/siwc/token-sharing-open-source/
preview-limitations: `store: false`, `stream: true`, histórico inteiro em `input`, instruções em
`instructions` (itens `system` são recusados) e nenhum dos campos recusados (`temperature`,
`max_output_tokens`, `previous_response_id`, `metadata`...). Só vão as ferramentas da lista
fechada do Alfred, como nos outros motores; nenhuma ferramenta hospedada.

O token vem de um provedor (`Callable[[bool], str]`; o argumento pede renovação). Ele nunca é
registrado em log nem aparece em mensagem de erro.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Callable, Iterator, Mapping, Sequence
from typing import Any

import httpx
from openjarvis.core.types import Message
from openjarvis.engine._base import EngineConnectionError
from openjarvis.engine._stubs import InferenceEngine

from alfred.engines.chatgpt_auth import RECURSO

URL_RESPOSTAS = f"{RECURSO}/responses"
URL_MODELOS = f"{RECURSO}/models"
TIMEOUT_SEGUNDOS = 120.0
CAMPOS_PROIBIDOS = frozenset(
    {
        "background",
        "conversation",
        "max_output_tokens",
        "max_tool_calls",
        "metadata",
        "moderation",
        "multi_agent",
        "prompt",
        "prompt_cache_retention",
        "previous_response_id",
        "safety_identifier",
        "temperature",
        "top_logprobs",
        "top_p",
        "truncation",
        "user",
    }
)

MENSAGEM_REDE = "Não consegui falar com a OpenAI. Confira a internet e tente de novo."
MENSAGEM_AUTENTICACAO = "A OpenAI recusou o login. Entre de novo com o ChatGPT nas Configurações."
MENSAGEM_COTA = "O limite de uso do ChatGPT foi atingido. Espere um pouco ou use outro motor."
MENSAGEM_GENERICA = "A OpenAI não conseguiu responder agora."


class ErroChatGPT(Exception):
    """Falha da OpenAI. `status_code` deixa o roteador tratar 429 como recuperável."""

    def __init__(self, mensagem: str, status_code: int | None = None) -> None:
        super().__init__(mensagem)
        self.status_code = status_code


def mensagens_para_entrada(mensagens: Sequence[Message]) -> tuple[str, list[dict[str, Any]]]:
    """Converte as mensagens do Alfred em (`instructions`, `input`) da API Responses."""
    instrucoes: list[str] = []
    itens: list[dict[str, Any]] = []
    for mensagem in mensagens:
        papel = mensagem.role.value
        texto = mensagem.content or ""
        if papel == "system":
            if texto:
                instrucoes.append(texto)
        elif papel == "user":
            itens.append({"role": "user", "content": texto})
        elif papel == "assistant":
            if texto:
                itens.append({"role": "assistant", "content": texto})
            for chamada in mensagem.tool_calls or []:
                itens.append(
                    {
                        "type": "function_call",
                        "call_id": chamada.id,
                        "name": chamada.name,
                        "arguments": chamada.arguments or "{}",
                    }
                )
        elif papel == "tool":
            itens.append(
                {
                    "type": "function_call_output",
                    "call_id": mensagem.tool_call_id or "",
                    "output": texto,
                }
            )
    return "\n\n".join(instrucoes), itens


def ferramentas_para_responses(esquemas: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Esquemas no formato do chat completions (`{"type","function":{...}}`) para o da Responses."""
    saida: list[dict[str, Any]] = []
    for esquema in esquemas:
        funcao = esquema.get("function") if isinstance(esquema.get("function"), Mapping) else None
        if funcao is None:
            continue
        saida.append(
            {
                "type": "function",
                "name": funcao["name"],
                "description": funcao.get("description", ""),
                "parameters": funcao.get("parameters", {"type": "object", "properties": {}}),
            }
        )
    return saida


def montar_corpo(
    mensagens: Sequence[Message], *, model: str, tools: Sequence[Mapping[str, Any]] | None
) -> dict[str, Any]:
    instrucoes, entrada = mensagens_para_entrada(mensagens)
    corpo: dict[str, Any] = {"model": model, "input": entrada, "store": False, "stream": True}
    if instrucoes:
        corpo["instructions"] = instrucoes
    funcoes = ferramentas_para_responses(tools or [])
    if funcoes:
        corpo["tools"] = funcoes
    assert not (CAMPOS_PROIBIDOS & corpo.keys())  # nunca manda campo recusado pelo preview
    return corpo


def _eventos_sse(linhas: Iterator[str]) -> Iterator[dict[str, Any]]:
    """Lê eventos SSE (`data: {...}`); ignora comentários, `[DONE]` e dados que não são JSON."""
    for linha in linhas:
        if not linha.startswith("data:"):
            continue
        dados = linha[5:].strip()
        if not dados or dados == "[DONE]":
            continue
        try:
            evento = json.loads(dados)
        except json.JSONDecodeError:
            continue
        if isinstance(evento, dict):
            yield evento


def consumir_resposta(linhas: Iterator[str], *, modelo: str) -> dict[str, Any]:
    """Junta o fluxo de eventos no dicionário que o chat do Alfred espera."""
    texto: list[str] = []
    chamadas: list[dict[str, Any]] = []
    uso: Mapping[str, Any] = {}
    concluida = False
    for evento in _eventos_sse(linhas):
        tipo = evento.get("type")
        if tipo == "response.output_text.delta":
            texto.append(str(evento.get("delta", "")))
        elif tipo == "response.output_item.done":
            item = evento.get("item") or {}
            if isinstance(item, dict) and item.get("type") == "function_call":
                chamadas.append(
                    {
                        "id": str(item.get("call_id") or item.get("id") or ""),
                        "name": str(item.get("name") or ""),
                        "arguments": str(item.get("arguments") or "{}"),
                    }
                )
        elif tipo in ("response.failed", "response.incomplete", "error"):
            resposta = evento.get("response") or {}
            erro = (resposta.get("error") if isinstance(resposta, dict) else None) or evento
            codigo = str(erro.get("code") or "erro_desconhecido") if isinstance(erro, dict) else ""
            raise ErroChatGPT(f"{MENSAGEM_GENERICA} (código: {codigo})")
        elif tipo == "response.completed":
            resposta = evento.get("response") or {}
            if isinstance(resposta, dict) and isinstance(resposta.get("usage"), dict):
                uso = resposta["usage"]
            concluida = True
    if not concluida:
        raise ErroChatGPT(MENSAGEM_GENERICA)
    entrada = int(uso.get("input_tokens", 0) or 0)
    saida = int(uso.get("output_tokens", 0) or 0)
    resultado: dict[str, Any] = {
        "content": "".join(texto),
        "usage": {
            "prompt_tokens": entrada,
            "completion_tokens": saida,
            "total_tokens": int(uso.get("total_tokens", entrada + saida) or 0),
        },
        "model": modelo,
        "finish_reason": "tool_calls" if chamadas else "stop",
    }
    if chamadas:
        resultado["tool_calls"] = chamadas
    return resultado


PREFIXOS_CONVERSA = ("gpt-", "o1", "o3", "o4", "chatgpt-")
PALAVRAS_FORA = (
    "audio",
    "realtime",
    "transcribe",
    "tts",
    "image",
    "embedding",
    "moderation",
    "search",
)


def _modelo_de_conversa(identificador: str) -> bool:
    """Na lista da chave de API vêm também voz, imagem e embeddings; só interessa conversa."""
    return identificador.startswith(PREFIXOS_CONVERSA) and not any(
        p in identificador for p in PALAVRAS_FORA
    )


def _erro_http(status: int, autenticacao: str = MENSAGEM_AUTENTICACAO) -> ErroChatGPT:
    if status in (401, 403):
        return ErroChatGPT(autenticacao, status)
    if status == 429:
        return ErroChatGPT(MENSAGEM_COTA, status)
    return ErroChatGPT(f"{MENSAGEM_GENERICA} (HTTP {status})", status)


# O OpenJarvis não tem tipos para InferenceEngine; o mypy a vê como Any.
class ChatGPTEngine(InferenceEngine):  # type: ignore[misc]
    """Fala com `POST /v1/responses`. O token vem do provedor, renovado quando preciso."""

    engine_id = "chatgpt"
    is_cloud = True

    def __init__(
        self,
        provedor_token: Callable[[bool], str],
        *,
        cliente: httpx.Client | None = None,
        mensagem_autenticacao: str = MENSAGEM_AUTENTICACAO,
    ) -> None:
        self._provedor_token = provedor_token
        self._autenticacao = mensagem_autenticacao
        self._proprio = cliente is None  # só fecha o cliente que ele mesmo criou
        self._cliente = cliente or httpx.Client(timeout=TIMEOUT_SEGUNDOS)

    def _enviar(self, corpo: dict[str, Any], *, renovar: bool) -> dict[str, Any]:
        token = self._provedor_token(renovar)
        try:
            with self._cliente.stream(
                "POST",
                URL_RESPOSTAS,
                json=corpo,
                headers={"Authorization": f"Bearer {token}", "Accept": "text/event-stream"},
                timeout=TIMEOUT_SEGUNDOS,
                follow_redirects=False,
            ) as resposta:
                if resposta.status_code == 401 and not renovar:
                    raise _Renovar
                if resposta.status_code != 200:
                    resposta.read()  # drena sem usar o corpo: ele pode ecoar dados do pedido
                    raise _erro_http(resposta.status_code, self._autenticacao)
                return consumir_resposta(resposta.iter_lines(), modelo=str(corpo["model"]))
        except httpx.HTTPError as erro:
            raise EngineConnectionError(MENSAGEM_REDE) from erro

    def generate(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> dict[str, Any]:
        # `temperature` e `max_tokens` existem só na assinatura da base: o preview recusa os dois.
        corpo = montar_corpo(messages, model=model, tools=kwargs.get("tools"))
        try:
            return self._enviar(corpo, renovar=False)
        except _Renovar:
            return self._enviar(corpo, renovar=True)

    async def stream(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        # `generate` é síncrono (HTTP de até 2 min): vai para outra thread e não trava o servidor.
        resposta = await asyncio.to_thread(self.generate, messages, model=model, **kwargs)
        yield str(resposta.get("content", ""))

    def list_models(self) -> list[str]:
        token = self._provedor_token(False)
        try:
            resposta = self._cliente.get(
                URL_MODELOS,
                headers={"Authorization": f"Bearer {token}"},
                timeout=30.0,
                follow_redirects=False,
            )
        except httpx.HTTPError as erro:
            raise EngineConnectionError(MENSAGEM_REDE) from erro
        if resposta.status_code != 200:
            raise _erro_http(resposta.status_code, self._autenticacao)
        try:
            corpo = resposta.json()
            modelos = corpo.get("models", [])
            catalogo = corpo.get("data", [])
        except (ValueError, AttributeError):
            return []
        if (
            catalogo
        ):  # chave de API: lista padrão `{"data": [{"id": ...}]}`, com modelos de todo tipo
            ids = sorted(
                str(m["id"])
                for m in catalogo
                if isinstance(m, dict) and isinstance(m.get("id"), str)
            )
            return [i for i in ids if _modelo_de_conversa(i)]
        return [
            str(m["slug"])
            for m in modelos
            if isinstance(m, dict) and m.get("visibility") == "list" and m.get("slug")
        ]

    def health(self) -> bool:
        try:
            self.list_models()
        except (ErroChatGPT, EngineConnectionError, Exception):
            return False
        return True

    def close(self) -> None:
        if self._proprio:
            self._cliente.close()


class _Renovar(Exception):
    """Interno: a OpenAI respondeu 401 e o token ainda não foi renovado nesta chamada."""
