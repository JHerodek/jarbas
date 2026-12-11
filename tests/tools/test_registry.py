import pytest

from jarbas.tools.registry import ToolError, ToolRegistry


def _registry() -> ToolRegistry:
    registry = ToolRegistry()

    @registry.register("Soma dois inteiros.")
    def soma(a: int, b: int) -> int:
        return a + b

    @registry.register("Repete um texto.")
    def repete(texto: str, vezes: int = 1) -> str:
        return texto * vezes

    return registry


def test_registra_e_gera_esquema_das_anotacoes() -> None:
    specs = {spec.name: spec for spec in _registry().specs()}

    assert set(specs) == {"soma", "repete"}
    assert specs["soma"].description == "Soma dois inteiros."
    assert specs["soma"].parameters == {
        "type": "object",
        "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
        "required": ["a", "b"],
        "additionalProperties": False,
    }
    assert specs["repete"].parameters["required"] == ["texto"]


def test_chamada_valida_executa_a_ferramenta() -> None:
    registry = _registry()

    assert registry.call("soma", {"a": 2, "b": 3}) == 5
    assert registry.call("repete", {"texto": "ab"}) == "ab"


def test_argumento_de_tipo_errado_e_rejeitado() -> None:
    with pytest.raises(ToolError, match="esperado integer"):
        _registry().call("soma", {"a": "2", "b": 3})


def test_bool_nao_vale_como_inteiro() -> None:
    with pytest.raises(ToolError):
        _registry().call("soma", {"a": True, "b": 3})


def test_argumento_desconhecido_e_rejeitado() -> None:
    with pytest.raises(ToolError, match="desconhecido: extra"):
        _registry().call("soma", {"a": 1, "b": 2, "extra": 3})


def test_argumento_obrigatorio_faltando_e_rejeitado() -> None:
    with pytest.raises(ToolError, match="falta o argumento: b"):
        _registry().call("soma", {"a": 1})


def test_ferramenta_desconhecida_e_rejeitada() -> None:
    with pytest.raises(ToolError, match="desconhecida: apagar_tudo"):
        _registry().call("apagar_tudo", {})


def test_nome_duplicado_e_rejeitado() -> None:
    registry = _registry()

    with pytest.raises(ValueError, match="já registrada"):
        registry.add(lambda: None, "outra", name="soma")


def test_tipo_sem_suporte_e_rejeitado_no_registro() -> None:
    registry = ToolRegistry()

    def lista(itens: list[str]) -> None:
        return None

    with pytest.raises(ValueError, match="tipo sem suporte"):
        registry.add(lista, "não aceita listas")


def test_parametro_sem_anotacao_e_rejeitado_no_registro() -> None:
    registry = ToolRegistry()

    def sem_tipo(x) -> None:  # type: ignore[no-untyped-def]
        return None

    with pytest.raises(ValueError, match="tipo sem suporte"):
        registry.add(sem_tipo, "sem anotação")


def test_falha_comum_da_ferramenta_vira_tool_error_sem_detalhes() -> None:
    registry = ToolRegistry()

    @registry.register("Lê um arquivo binário.")
    def le() -> str:
        raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "C:/Users/fulano/segredo.bin")

    with pytest.raises(ToolError) as caught:
        registry.call("le", {})
    assert str(caught.value) == "erro ao executar le"  # mensagem fixa: sem caminho


def test_descricao_de_parametro_entra_no_esquema() -> None:
    registry = ToolRegistry()

    @registry.register("Procura.", params={"query": "Palavra a procurar, ex.: contrato"})
    def procurar(query: str, pasta: str = "") -> str:
        return query

    props = registry.specs()[0].parameters["properties"]
    assert props["query"] == {"type": "string", "description": "Palavra a procurar, ex.: contrato"}
    assert props["pasta"] == {"type": "string"}


def test_descricao_de_parametro_inexistente_e_recusada() -> None:
    registry = ToolRegistry()

    def procurar(query: str) -> str:
        return query

    with pytest.raises(ValueError, match="inexistente"):
        registry.add(procurar, "Procura.", params={"consulta": "x"})
