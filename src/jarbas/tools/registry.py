"""Registro único de ferramentas do Jarbas.

É a lista fechada de ações que um motor pode executar. Claude, Gemini e Gemma recebem
as mesmas entradas daqui, e nenhuma ferramenta existe fora deste registro.
Os argumentos são validados antes de qualquer chamada; nada é executado por texto.

Ferramentas marcadas `confirms` só executam depois que a tela confirma (`Sim`). A
confirmação fica aqui, no registro, e não em cada motor: por isso os motores chamam
`acall`, que espera a resposta do usuário com tempo limite.
"""

import asyncio
import inspect
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Any, get_type_hints

from jarbas.engines.base import ToolSpec

# Tipos Python aceitos nos parâmetros e o tipo JSON correspondente.
_JSON_TYPES: dict[type, str] = {str: "string", int: "integer", float: "number", bool: "boolean"}
# Pergunta à tela: devolve True se o usuário confirmar a ação.
Confirm = Callable[[str, dict[str, Any]], Awaitable[bool]]
# Prepara o que a tela mostra antes de confirmar (ex.: destinatário resolvido), sem executar.
Preview = Callable[..., Mapping[str, str]]
DEFAULT_CONFIRM_TIMEOUT_SECONDS = 30.0


class ToolError(Exception):
    """Chamada recusada: ferramenta desconhecida, argumentos inválidos ou sem confirmação."""


@dataclass(frozen=True)
class _Entry:
    spec: ToolSpec
    func: Callable[..., Any]
    param_types: Mapping[str, type]
    required: frozenset[str]
    confirms: bool
    preview: Preview | None


class ToolRegistry:
    """Guarda as ferramentas, gera o esquema para os motores e valida as chamadas."""

    def __init__(self) -> None:
        self._entries: dict[str, _Entry] = {}
        self._listeners: list[Callable[[str, bool], None]] = []
        self._confirm: Confirm | None = None
        self._confirm_timeout = DEFAULT_CONFIRM_TIMEOUT_SECONDS
        self._external_content = False

    def add_listener(self, listener: Callable[[str, bool], None]) -> None:
        """Avisa `listener(nome, ok)` depois de cada ação executada (ok=False se ela falhou).

        Chamadas recusadas antes de executar (ferramenta desconhecida, argumento inválido,
        confirmação negada) não avisam ninguém: nada foi executado.
        """
        self._listeners.append(listener)

    @property
    def external_content(self) -> bool:
        """Verdadeiro depois que a rodada leu conteúdo externo (e-mail, chat) nesta rodada."""
        return self._external_content

    def mark_external_content(self) -> None:
        """Bloqueia as ações que pedem confirmação até o próximo pedido do usuário.

        Texto lido de e-mail ou de chat é dado: se ele pedir uma ação (enviar, ligar, digitar,
        clicar), essa ação não sai. Quem começa um pedido novo chama `clear_external_content`.
        """
        self._external_content = True

    def clear_external_content(self) -> None:
        """Chamado a cada pedido novo do usuário."""
        self._external_content = False

    def set_confirmation(self, confirm: Confirm | None, timeout_seconds: float) -> None:
        """Define quem pergunta à tela e quanto tempo esperar pela resposta."""
        self._confirm = confirm
        self._confirm_timeout = timeout_seconds

    def register(
        self, description: str, confirms: bool = False, preview: Preview | None = None
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Decorador: registra a função com o nome dela e a descrição dada."""

        def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
            self.add(func, description, confirms=confirms, preview=preview)
            return func

        return decorator

    def add(
        self,
        func: Callable[..., Any],
        description: str,
        name: str | None = None,
        confirms: bool = False,
        preview: Preview | None = None,
    ) -> None:
        """Registra a função. O esquema dos parâmetros vem das anotações de tipo.

        Com `confirms=True`, a ferramenta só roda depois de a tela confirmar (`acall`). O
        `preview`, se houver, devolve o que a tela mostra na confirmação (ex.: destinatário
        resolvido); sem ele, a tela mostra os argumentos.
        """
        tool_name = name or func.__name__
        if tool_name in self._entries:
            raise ValueError(f"ferramenta já registrada: {tool_name}")

        hints = get_type_hints(func)
        param_types: dict[str, type] = {}
        required: set[str] = set()
        properties: dict[str, dict[str, str]] = {}

        for param in inspect.signature(func).parameters.values():
            if param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
                raise ValueError(f"{tool_name}: *args e **kwargs não são aceitos")
            py_type = hints.get(param.name)
            if py_type not in _JSON_TYPES:
                raise ValueError(
                    f"{tool_name}.{param.name}: tipo sem suporte (use str, int, float ou bool)"
                )
            assert isinstance(py_type, type)
            param_types[param.name] = py_type
            properties[param.name] = {"type": _JSON_TYPES[py_type]}
            if param.default is inspect.Parameter.empty:
                required.add(param.name)

        parameters: dict[str, Any] = {
            "type": "object",
            "properties": properties,
            "required": sorted(required),
            "additionalProperties": False,
        }
        spec = ToolSpec(name=tool_name, description=description, parameters=parameters)
        self._entries[tool_name] = _Entry(
            spec=spec,
            func=func,
            param_types=param_types,
            required=frozenset(required),
            confirms=confirms,
            preview=preview,
        )

    def specs(self) -> list[ToolSpec]:
        """Descrições de todas as ferramentas, na forma que os motores recebem."""
        return [entry.spec for entry in self._entries.values()]

    def call(self, name: str, args: Mapping[str, Any]) -> Any:
        """Valida os argumentos e executa a ferramenta. Lança `ToolError` se recusar.

        Ferramenta que pede confirmação não roda aqui: use `acall`.
        """
        entry = self._validate(name, args)
        if entry.confirms:
            raise ToolError(f"{name}: precisa de confirmação na tela")
        return self._execute(name, entry, args)

    async def acall(self, name: str, args: Mapping[str, Any]) -> Any:
        """Como `call`, mas espera a confirmação da tela para ferramentas que a pedem.

        Sem confirmação configurada, sem resposta no tempo limite ou com recusa, a ferramenta
        não roda e a chamada lança `ToolError`. A execução sai da thread da interface.
        """
        entry = self._validate(name, args)
        if entry.confirms:
            if self._external_content:
                raise ToolError(f"{name}: não faço ações enquanto leio conteúdo externo")
            shown = await asyncio.to_thread(self._preview, name, entry, args)
            await self._wait_confirmation(name, shown)
        return await asyncio.to_thread(self._execute, name, entry, args)

    def call_confirmed(self, name: str, args: Mapping[str, Any]) -> Any:
        """Executa uma ferramenta que pede confirmação, quando o usuário já disse sim por voz.

        Só a voz usa isto: a frase "sim" depois da pergunta falada é a confirmação. Não pergunta
        de novo na tela. Com conteúdo externo lido nesta rodada, recusa como `acall`.
        """
        entry = self._validate(name, args)
        if self._external_content:
            raise ToolError(f"{name}: não faço ações enquanto leio conteúdo externo")
        return self._execute(name, entry, args)

    def _validate(self, name: str, args: Mapping[str, Any]) -> _Entry:
        entry = self._entries.get(name)
        if entry is None:
            raise ToolError(f"ferramenta desconhecida: {name}")

        unknown = set(args) - set(entry.param_types)
        if unknown:
            raise ToolError(f"{name}: argumento desconhecido: {', '.join(sorted(unknown))}")

        missing = entry.required - set(args)
        if missing:
            raise ToolError(f"{name}: falta o argumento: {', '.join(sorted(missing))}")

        for arg_name, value in args.items():
            expected = entry.param_types[arg_name]
            if not _matches(value, expected):
                raise ToolError(
                    f"{name}.{arg_name}: esperado {_JSON_TYPES[expected]}, "
                    f"recebido {type(value).__name__}"
                )
        return entry

    def _preview(self, name: str, entry: _Entry, args: Mapping[str, Any]) -> dict[str, Any]:
        """O que a tela mostra: o `preview` da ferramenta, ou os próprios argumentos."""
        if entry.preview is None:
            return dict(args)
        try:
            return dict(entry.preview(**args))
        except ToolError:
            raise
        except Exception as exc:
            raise ToolError(f"erro ao preparar {name}") from exc

    async def _wait_confirmation(self, name: str, shown: Mapping[str, Any]) -> None:
        if self._confirm is None:
            raise ToolError(f"{name}: confirmação indisponível")
        try:
            allowed = await asyncio.wait_for(
                self._confirm(name, dict(shown)), timeout=self._confirm_timeout
            )
        except TimeoutError as exc:
            raise ToolError(f"{name}: sem confirmação; ação cancelada") from exc
        if not allowed:
            raise ToolError(f"{name}: ação recusada pelo usuário")

    def _execute(self, name: str, entry: _Entry, args: Mapping[str, Any]) -> Any:
        try:
            result = entry.func(**args)
        except ToolError:
            self._notify(name, False)
            raise
        except Exception as exc:
            # Falha comum (arquivo binário, permissão, programa ausente) vira `ToolError` para
            # todos os motores e para a voz. Mensagem fixa: a original pode trazer caminhos.
            self._notify(name, False)
            raise ToolError(f"erro ao executar {name}") from exc
        self._notify(name, True)
        return result

    def _notify(self, name: str, ok: bool) -> None:
        for listener in self._listeners:
            listener(name, ok)


def _matches(value: Any, expected: type) -> bool:
    """Confere o tipo sem aceitar bool como número e sem converter texto."""
    if expected is bool:
        return isinstance(value, bool)
    if expected is int:
        return isinstance(value, int) and not isinstance(value, bool)
    if expected is float:
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, expected)
