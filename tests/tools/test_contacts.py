"""AC007 (parte do Outlook): busca de contato por nome e apelido, sem acento nem maiúscula."""

import pytest

from jarbas.tools.contacts import ContactRecord, find_contacts, resolve_contact
from jarbas.tools.registry import ToolError

CONTATOS = [
    ContactRecord("Ana Souza", ("Aninha",), "ana.souza@exemplo.com"),
    ContactRecord("Ana Paula Lima", (), "ana.lima@exemplo.com"),
    ContactRecord("João Almeida", ("Joãozinho",), "joao@exemplo.com"),
    ContactRecord("Bia Ribeiro", (), "bia@exemplo.com"),
]


def test_acha_por_nome_sem_acento_nem_maiuscula() -> None:
    assert resolve_contact(CONTATOS, "JOAO almeida").email == "joao@exemplo.com"


def test_acha_pelo_apelido() -> None:
    assert resolve_contact(CONTATOS, "aninha").name == "Ana Souza"


def test_nome_exato_devolve_so_o_contato_exato() -> None:
    # "Bia" é nome exato de um contato; não deve trazer outros que apenas contenham o texto.
    assert [r.name for r in find_contacts(CONTATOS, "Bia")] == ["Bia Ribeiro"]


def test_varios_resultados_pedem_nome_completo_sem_listar_contatos() -> None:
    with pytest.raises(ToolError) as erro:
        resolve_contact(CONTATOS, "Ana")
    mensagem = str(erro.value)
    assert "mais de um contato" in mensagem
    assert "Souza" not in mensagem and "@" not in mensagem


def test_sem_resultado_recusa_e_nao_inventa() -> None:
    with pytest.raises(ToolError, match="não achei contato com o nome Carlos"):
        resolve_contact(CONTATOS, "Carlos")


def test_nome_vazio_e_recusado() -> None:
    with pytest.raises(ToolError, match="nome do contato"):
        find_contacts(CONTATOS, "   ")


def test_nomes_de_resultado_de_busca_sem_acento_e_com_igual_antes_de_parcial() -> None:
    from jarbas.tools.contacts import match_names

    resultados = ["Carlos Lima, Online", "Carla Mota", "Carlos"]

    assert match_names(resultados, "CARLOS") == ["Carlos"]
    assert match_names(resultados, "carla") == ["Carla Mota"]
    assert match_names(resultados, "Pedro") == []
