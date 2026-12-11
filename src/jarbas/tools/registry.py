"""Registro único de ferramentas do Jarbas.

É a lista fechada de ações que um motor pode executar. Claude, Gemini e a IA local recebem
as mesmas entradas daqui, e nenhuma ferramenta existe fora deste registro.
Os argumentos são validados antes de qualquer chamada; nada é executado por texto.

Ferramentas marcadas `confirms` só executam depois que a tela confirma (`Sim`). A
confirmação fica aqui, no registro, e não em cada motor: por isso os motores chamam
`acall`, que espera a resposta do usuário com tempo limite.

Ferramentas marcadas `voice_blocked` (o terminal) são recusadas enquanto um pedido de voz
estiver em andamento, mesmo que o motor as chame: voz nunca vira shell (constituição, regra 3).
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
DEFAULT_CONFIRM_TIMEOUT_SECONDS = 30.0
VOICE_BLOCKED_MESSAGE = "Por segurança, o terminal não roda por comando de voz. Digite o pedido."


class ToolError(Exception):
    """Chamada recusada: ferramenta desconhecida, argumentos inválidos ou sem confirmação."""


@dataclass(frozen=True)
class _Entry:
    spec: ToolSpec
    func: Callable[..., Any]
    param_types: Mapping[str, type]
    required: frozenset[str]
    confirms: bool
    # Texto que a tela mostra antes de confirmar (ex.: destinatário resolvido). Opcional.
    describe: Callable[..., str] | None
    # Recusada enquanto um pedido de voz estiver em andamento (ex.: terminal).
    voice_blocked: bool = False


class ToolRegistry:
    """Guarda as ferramentas, gera o esquema para os motores e valida as chamadas."""

    def __init__(self) -> None:
        self._entries: dict[str, _Entry] = {}
        self._listeners: list[Callable[[str, bool], None]] = []
        self._confirm: Confirm | None = None
        self._confirm_timeout = DEFAULT_CONFIRM_TIMEOUT_SECONDS
        self._voice_active: Callable[[], bool] = lambda: False

    def set_voice_check(self, voice_active: Callable[[], bool]) -> None:
        """Define quem diz se o pedido em andamento veio da voz (bloqueia `voice_blocked`)."""
        self._voice_active = voice_active

    def add_listener(self, listener: Callable[[str, bool], None]) -> None:
        """Avisa `listener(nome, ok)` depois de cada ação executada (ok=False se ela falhou).

        Chamadas recusadas antes de executar (ferramenta desconhecida, argumento inválido,
        confirmação negada) não avisam ninguém: nada foi executado.
        """
        self._listeners.append(listener)

    def set_confirmation(self, confirm: Confirm | None, timeout_seconds: float) -> None:
        """Define quem pergunta à tela e quanto tempo esperar pela resposta."""
        self._confirm = confirm
        self._confirm_timeout = timeout_seconds

    def register(
        self,
        description: str,
        confirms: bool = False,
        params: Mapping[str, str] | None = None,
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Decorador: registra a função com o nome dela e a descrição dada."""

        def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
            self.add(func, description, confirms=confirms, params=params)
            return func

        return decorator

    def add(
        self,
        func: Callable[..., Any],
        description: str,
        name: str | None = None,
        confirms: bool = False,
        describe: Callable[..., str] | None = None,
        voice_blocked: bool = False,
        params: Mapping[str, str] | None = None,
    ) -> None:
        """Registra a função. O esquema dos parâmetros vem das anotações de tipo.

        `params` descreve cada parâmetro (com exemplo): modelos pequenos, como a IA local,
        só acertam os argumentos com essas descrições (F9-T14).

        Com `confirms=True`, a ferramenta só roda depois de a tela confirmar (`acall`).
        Com `describe`, a tela mostra o texto que ele devolve com os mesmos argumentos.
        """
        tool_name = name or func.__name__
        if tool_name in self._entries:
            raise ValueError(f"ferramenta já registrada: {tool_name}")

        params = params or {}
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
            if param.name in params:
                properties[param.name]["description"] = params[param.name]
            if param.default is inspect.Parameter.empty:
                required.add(param.name)

        unknown = set(params) - set(properties)
        if unknown:
            raise ValueError(f"{tool_name}: descrição de parâmetro inexistente: {sorted(unknown)}")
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
            describe=describe,
            voice_blocked=voice_blocked,
        )

    def specs(self) -> list[ToolSpec]:
        """Descrições de todas as ferramentas, na forma que os motores recebem."""
        return [entry.spec for entry in self._entries.values()]

    def requires_confirmation(self, name: str) -> bool:
        """True se a ferramenta só roda depois de a tela confirmar."""
        entry = self._entries.get(name)
        return entry is not None and entry.confirms

    def call(self, name: str, args: Mapping[str, Any]) -> Any:
        """Valida os argumentos e executa a ferramenta. Lança `ToolError` se recusar.

        Ferramenta que pede confirmação não roda aqui: use `acall`.
        """
        entry = self._validate(name, args)
        self._check_voice(entry)
        if entry.confirms:
            raise ToolError(f"{name}: precisa de confirmação na tela")
        return self._execute(name, entry, args)

    async def acall(self, name: str, args: Mapping[str, Any]) -> Any:
        """Como `call`, mas espera a confirmação da tela para ferramentas que a pedem.

        Sem confirmação configurada, sem resposta no tempo limite ou com recusa, a ferramenta
        não roda e a chamada lança `ToolError`. A execução sai da thread da interface.
        """
        entry = self._validate(name, args)
        self._check_voice(entry)
        if entry.confirms:
            await self._wait_confirmation(entry, args)
        return await asyncio.to_thread(self._execute, name, entry, args)

    def _check_voice(self, entry: _Entry) -> None:
        if entry.voice_blocked and self._voice_active():
            raise ToolError(VOICE_BLOCKED_MESSAGE)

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

    async def _wait_confirmation(self, entry: _Entry, args: Mapping[str, Any]) -> None:
        name = entry.spec.name
        if self._confirm is None:
            raise ToolError(f"{name}: confirmação indisponível")
        shown = dict(args)
        if entry.describe is not None:
            try:
                # A chave `detalhe` só existe no pedido de confirmação, nunca na chamada.
                shown["detalhe"] = entry.describe(**args)
            except ToolError:
                raise
            except Exception as exc:
                raise ToolError(f"{name}: não consegui preparar a confirmação") from exc
        try:
            allowed = await asyncio.wait_for(
                self._confirm(name, shown), timeout=self._confirm_timeout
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
