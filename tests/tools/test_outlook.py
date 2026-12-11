"""AC008 e AC012 (e-mail): envio pelo COM simulado, anexo só de pasta permitida, tela mostra o
destinatário resolvido e nada de e-mail volta ao motor."""

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from jarbas.tools.contacts import ContactRecord
from jarbas.tools.outlook import OUTLOOK_MISSING, MailRecord, build_outlook_tools
from jarbas.tools.registry import ToolError, ToolRegistry

CONTATOS = [
    ContactRecord("Ana Souza", ("Aninha",), "ana.souza@exemplo.com"),
    ContactRecord("Bia Ribeiro", (), "bia@exemplo.com"),
]


class FakeOutlook:
    """Outlook simulado: guarda o que seria enviado. Nunca abre o Outlook de verdade."""

    def __init__(
        self,
        contatos: list[ContactRecord] | None = None,
        caixa: list[MailRecord] | None = None,
    ) -> None:
        self.contatos = CONTATOS if contatos is None else contatos
        self.caixa: list[MailRecord] = list(caixa or [])
        self.enviados: list[tuple[str, str, str, Path | None]] = []

    def contacts(self) -> list[ContactRecord]:
        return list(self.contatos)

    def send(self, email: str, subject: str, body: str, attachment: Path | None) -> None:
        self.enviados.append((email, subject, body, attachment))

    def inbox_since(self, since: datetime) -> list[MailRecord]:
        return [m for m in self.caixa if m.received > since]


class SemOutlook(FakeOutlook):
    def contacts(self) -> list[ContactRecord]:
        raise ToolError(OUTLOOK_MISSING)


@pytest.fixture
def pasta(tmp_path: Path) -> Path:
    root = tmp_path / "Permitida"
    root.mkdir()
    (root / "relatorio.pdf").write_bytes(b"%PDF")
    return root


def _setup(
    outlook: FakeOutlook, pasta: Path, aprova: bool = True
) -> tuple[ToolRegistry, list[dict[str, Any]]]:
    registry = build_outlook_tools(ToolRegistry(), [pasta], backend=outlook)
    mostradas: list[dict[str, Any]] = []

    async def confirma(name: str, shown: dict[str, Any]) -> bool:
        mostradas.append(shown)
        return aprova

    registry.set_confirmation(confirma, timeout_seconds=5)
    return registry, mostradas


def test_envia_para_o_contato_resolvido_com_anexo_da_pasta(pasta: Path) -> None:
    outlook = FakeOutlook()
    registry, _ = _setup(outlook, pasta)

    resposta = asyncio.run(
        registry.acall(
            "send_email",
            {
                "contact": "aninha",
                "subject": "Reunião",
                "body": "A reunião mudou para as 15h.",
                "attachment": "relatorio.pdf",
            },
        )
    )

    assert outlook.enviados == [
        (
            "ana.souza@exemplo.com",
            "Reunião",
            "A reunião mudou para as 15h.",
            (pasta / "relatorio.pdf").resolve(),
        )
    ]
    assert resposta == "E-mail enviado para Ana Souza."


def test_tela_mostra_o_destinatario_resolvido_antes_do_envio(pasta: Path) -> None:
    outlook = FakeOutlook()
    registry, mostradas = _setup(outlook, pasta)

    asyncio.run(
        registry.acall("send_email", {"contact": "Bia", "subject": "Oi", "body": "Chego logo"})
    )

    assert mostradas == [
        {
            "para": "Bia Ribeiro <bia@exemplo.com>",
            "assunto": "Oi",
            "texto": "Chego logo",
            "anexo": "",
        }
    ]


def test_sem_sim_na_tela_nao_envia(pasta: Path) -> None:
    outlook = FakeOutlook()
    registry, _ = _setup(outlook, pasta, aprova=False)

    with pytest.raises(ToolError, match="recusada"):
        asyncio.run(registry.acall("send_email", {"contact": "Bia", "subject": "Oi", "body": "x"}))
    assert outlook.enviados == []


@pytest.mark.parametrize("anexo", ["../segredo.pdf", str(Path("/etc/passwd"))])
def test_anexo_fora_da_pasta_permitida_e_recusado(pasta: Path, anexo: str) -> None:
    outlook = FakeOutlook()
    registry, mostradas = _setup(outlook, pasta)

    with pytest.raises(ToolError, match="fora das pastas permitidas"):
        asyncio.run(
            registry.acall(
                "send_email",
                {"contact": "Bia", "subject": "Oi", "body": "x", "attachment": anexo},
            )
        )
    assert outlook.enviados == []
    assert mostradas == []  # nem chega a perguntar


def test_contato_inexistente_nao_envia_nem_pergunta(pasta: Path) -> None:
    outlook = FakeOutlook()
    registry, mostradas = _setup(outlook, pasta)

    with pytest.raises(ToolError, match="não achei contato"):
        asyncio.run(
            registry.acall("send_email", {"contact": "Carlos", "subject": "Oi", "body": "x"})
        )
    assert outlook.enviados == [] and mostradas == []


def test_sem_outlook_classico_devolve_a_mensagem_definida(pasta: Path) -> None:
    registry, _ = _setup(SemOutlook(), pasta)

    with pytest.raises(ToolError) as erro:
        asyncio.run(registry.acall("send_email", {"contact": "Bia", "subject": "Oi", "body": "x"}))
    assert str(erro.value) == OUTLOOK_MISSING


def test_sem_assunto_e_recusado(pasta: Path) -> None:
    outlook = FakeOutlook()
    registry, _ = _setup(outlook, pasta)

    with pytest.raises(ToolError, match="assunto"):
        asyncio.run(registry.acall("send_email", {"contact": "Bia", "subject": " ", "body": "x"}))
    assert outlook.enviados == []


def test_resultado_ao_motor_nao_traz_endereco(pasta: Path) -> None:
    outlook = FakeOutlook()
    registry, _ = _setup(outlook, pasta)

    resposta = asyncio.run(
        registry.acall("send_email", {"contact": "Bia", "subject": "Oi", "body": "x"})
    )

    assert "@" not in resposta
