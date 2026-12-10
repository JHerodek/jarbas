"""Calculadora do painel (specs/widgets/calculator/spec.md).

A expressão é lida por um analisador próprio (descida recursiva) que aceita só
números, `+ - * /` e parênteses. Nunca usa `eval`, `exec` nem `subprocess`.
Os números usam `Decimal`, para não aparecer erro de ponto flutuante (0,1 + 0,2).
"""

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from jarbas.widgets.base import Widget

DIVISION_BY_ZERO = "Não é possível dividir por zero."
TOO_LARGE = "Resultado grande demais para calcular."
INVALID = "Expressão incompleta ou inválida."
HISTORY_LIMIT = 10

_TOKEN = re.compile(r"\s*(?:(\d+(?:[.,]\d+)?)|([+\-*/()]))")


class CalculatorError(ValueError):
    """Expressão que não pode ser calculada. A mensagem já está em pt-BR para a tela."""


@dataclass(frozen=True)
class _Token:
    kind: str  # "num" ou o próprio operador/parêntese
    text: str


def _tokenize(expression: str) -> list[_Token]:
    tokens: list[_Token] = []
    position = 0
    stripped = expression.rstrip()
    while position < len(stripped):
        match = _TOKEN.match(stripped, position)
        if match is None:
            raise CalculatorError(INVALID)
        number, operator = match.group(1), match.group(2)
        if number is not None:
            tokens.append(_Token("num", number.replace(",", ".")))
        else:
            tokens.append(_Token(operator, operator))
        position = match.end()
    if not tokens:
        raise CalculatorError(INVALID)
    return tokens


class _Parser:
    def __init__(self, tokens: list[_Token]) -> None:
        self._tokens = tokens
        self._index = 0

    def parse(self) -> Decimal:
        value = self._expr()
        if self._index != len(self._tokens):
            raise CalculatorError(INVALID)
        return value

    def _peek(self) -> str | None:
        return self._tokens[self._index].kind if self._index < len(self._tokens) else None

    def _take(self) -> _Token:
        if self._index >= len(self._tokens):
            raise CalculatorError(INVALID)
        token = self._tokens[self._index]
        self._index += 1
        return token

    def _expr(self) -> Decimal:
        value = self._term()
        while self._peek() in ("+", "-"):
            operator = self._take().kind
            right = self._term()
            value = value + right if operator == "+" else value - right
        return value

    def _term(self) -> Decimal:
        value = self._unary()
        while self._peek() in ("*", "/"):
            operator = self._take().kind
            right = self._unary()
            if operator == "*":
                value = value * right
            else:
                if right == 0:
                    raise CalculatorError(DIVISION_BY_ZERO)
                value = value / right
        return value

    def _unary(self) -> Decimal:
        if self._peek() in ("+", "-"):
            sign = self._take().kind
            value = self._unary()
            return -value if sign == "-" else value
        return self._factor()

    def _factor(self) -> Decimal:
        token = self._take()
        if token.kind == "num":
            try:
                return Decimal(token.text)
            except InvalidOperation:
                raise CalculatorError(INVALID) from None
        if token.kind == "(":
            value = self._expr()
            if self._take().kind != ")":
                raise CalculatorError(INVALID)
            return value
        raise CalculatorError(INVALID)


def calculate(expression: str) -> Decimal:
    """Calcula a expressão ou levanta `CalculatorError` com a mensagem para a tela."""
    if not expression.strip():
        raise CalculatorError(INVALID)
    try:
        return _Parser(_tokenize(expression)).parse()
    except RecursionError:
        # Parênteses ou sinais aninhados demais para o analisador recursivo.
        raise CalculatorError(INVALID) from None
    except ArithmeticError:
        # Estouro do Decimal (ex.: expoente gigante); a divisão por zero já tem mensagem própria.
        raise CalculatorError(TOO_LARGE) from None


def format_result(value: Decimal) -> str:
    """Resultado em formato brasileiro: vírgula decimal e sem zeros à direita."""
    text = format(value.normalize(), "f")
    if text in ("-0", "0E+1"):
        text = "0"
    return text.replace(".", ",")


class CalculatorWidget(Widget):
    widget_id = "calculadora"
    title = "Calculadora"
    width = 300
    height = 280

    def __init__(self) -> None:
        self.expression = ""
        self.result_text = ""
        self.error_text = ""
        self.history: list[tuple[str, str]] = []

    def submit(self, expression: str) -> None:
        """Calcula o texto digitado. Em erro, mantém o texto para correção."""
        self.expression = expression
        try:
            value = format_result(calculate(expression))
        except CalculatorError as error:
            self.result_text = ""
            self.error_text = str(error)
            return
        self.result_text = value
        self.error_text = ""
        self.history.append((expression.strip(), value))
        del self.history[:-HISTORY_LIMIT]

    def close(self) -> None:
        """Fechar o widget encerra a sessão: o histórico não é guardado."""
        self.history.clear()
