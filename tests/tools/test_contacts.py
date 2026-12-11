import pytest

from jarbas.tools.contacts import Contact, match_contacts, resolve_contact
from jarbas.tools.registry import ToolError

CONTATOS = [
    Contact(name="Ana Souza", alias="Aninha", address="ana@exemplo.com"),
    Contact(name="Ana Lima", alias="", address="analima@exemplo.com"),
    Contact(name="João Ferreira", alias="Joca", address="joao@exemplo.com"),
]


def test_busca_ignora_acento_e_caixa() -> None:
    assert [c.name for c in match_contacts("JOAO", CONTATOS)] == ["João Ferreira"]
    assert [c.name for c in match_contacts("joca", CONTATOS)] == ["João Ferreira"]
    assert [c.name for c in match_contacts("aninha", CONTATOS)] == ["Ana Souza"]


def test_nome_exato_vence_os_parciais() -> None:
    assert [c.name for c in match_contacts("Ana Lima", CONTATOS)] == ["Ana Lima"]


def test_varios_resultados_pedem_escolha() -> None:
    escolhidos: list[list[str]] = []

    def escolhe(nomes: list[str]) -> int | None:
        escolhidos.append(nomes)
        return 1

    contato = resolve_contact("ana", CONTATOS, escolhe)
    assert escolhidos == [["Ana Souza", "Ana Lima"]]
    assert contato.name == "Ana Lima"


def test_varios_sem_escolha_recusa_sem_adivinhar() -> None:
    with pytest.raises(ToolError, match="mais de um contato: Ana Souza, Ana Lima"):
        resolve_contact("ana", CONTATOS, None)
    with pytest.raises(ToolError, match="mais de um contato"):
        resolve_contact("ana", CONTATOS, lambda _nomes: None)


def test_sem_resultado_recusa() -> None:
    with pytest.raises(ToolError, match="não encontrei contato: Zé"):
        resolve_contact("Zé", CONTATOS, None)
