import ast
from pathlib import Path

import pytest

from jarbas.widgets import calculator
from jarbas.widgets.calculator import CalculatorError, CalculatorWidget, calculate, format_result

MODULE = Path(calculator.__file__)


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("12,5 * 4 + 3", "53"),
        ("10 / 4", "2,5"),
        ("12.5 * 4", "50"),
        ("2 + 3 * 4", "14"),
        ("(2 + 3) * 4", "20"),
        ("-3 + 5", "2"),
        ("0,1 + 0,2", "0,3"),
    ],
)
def test_operacoes_e_precedencia(expression: str, expected: str) -> None:
    assert format_result(calculate(expression)) == expected


def test_divisao_por_zero_mostra_mensagem_clara() -> None:
    widget = CalculatorWidget()

    widget.submit("5 / (2 - 2)")

    assert widget.error_text == "Não é possível dividir por zero."
    assert widget.result_text == ""


@pytest.mark.parametrize("expression", ["2 +", "(2 + 3", "", "   ", "2 3", "*4"])
def test_expressao_incompleta_mostra_mensagem_e_mantem_texto(expression: str) -> None:
    widget = CalculatorWidget()

    widget.submit(expression)

    assert widget.error_text == "Expressão incompleta ou inválida."
    assert widget.expression == expression


@pytest.mark.parametrize(
    "malicious",
    [
        "__import__('os').system('calc')",
        "open('x')",
        "1; import os",
        "2 ** 3",
        "abs(-1)",
    ],
)
def test_expressao_maliciosa_e_rejeitada_sem_executar(malicious: str) -> None:
    with pytest.raises(CalculatorError):
        calculate(malicious)


def test_modulo_nao_usa_eval_exec_nem_subprocess() -> None:
    tree = ast.parse(MODULE.read_text(encoding="utf-8"))
    chamadas = {
        node.func.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    importados = {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    } | {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}

    assert not chamadas & {"eval", "exec", "compile", "__import__"}
    assert "subprocess" not in importados


def test_historico_fica_so_na_sessao() -> None:
    widget = CalculatorWidget()
    widget.submit("1 + 1")

    assert widget.history == [("1 + 1", "2")]
    widget.close()
    assert widget.history == []


@pytest.mark.parametrize("expression", ["(" * 2000 + "1" + ")" * 2000, "-" * 5000 + "1"])
def test_aninhamento_profundo_vira_mensagem_e_nao_derruba(expression: str) -> None:
    widget = CalculatorWidget()
    widget.submit(expression)
    assert widget.error_text == calculator.INVALID
