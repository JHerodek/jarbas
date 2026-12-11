import asyncio
from datetime import datetime
from pathlib import Path

import pytest

from jarbas.tools.contacts import Contact
from jarbas.tools.outlook import NO_CLASSIC_OUTLOOK, MailItem, build_outlook_tools
from jarbas.tools.registry import ToolError, ToolRegistry


class OutlookFalso:
    def __init__(self, classico: bool = True) -> None:
        self.classico = classico
        self.enviados: list[tuple[str, str, str, str | None]] = []

    def classic_available(self) -> bool:
        return self.classico

    def contacts(self) -> list[Contact]:
        return [
            Contact(name="Ana Souza", alias="Aninha", address="ana@exemplo.com"),
            Contact(name="Bruno Dias", address="bruno@exemplo.com"),
            Contact(name="Carla Sem Email", address=""),
        ]

    def send(self, address: str, subject: str, body: str, attachment: str | None) -> None:
        self.enviados.append((address, subject, body, attachment))

    def inbox_since(self, since: datetime) -> list[MailItem]:
        return []


@pytest.fixture
def pastas(tmp_path: Path) -> tuple[Path, Path]:
    permitida = tmp_path / "Documentos"
    fora = tmp_path / "fora"
    permitida.mkdir()
    fora.mkdir()
    (permitida / "proposta.docx").write_text("x", encoding="utf-8")
    (permitida / "instalador.exe").write_text("x", encoding="utf-8")
    (fora / "segredo.pdf").write_text("x", encoding="utf-8")
    return permitida, fora


def _registro(pasta: Path, outlook: OutlookFalso) -> ToolRegistry:
    registro = ToolRegistry()
    build_outlook_tools(registro, [pasta], backend=outlook, chooser=lambda _nomes: 0)

    async def sim(_nome: str, _args: dict[str, object]) -> bool:
        return True

    registro.set_confirmation(sim, timeout_seconds=1)
    return registro


def _enviar(registro: ToolRegistry, **args: str) -> str:
    return asyncio.run(registro.acall("send_email", args))


def test_envia_para_o_endereco_resolvido_e_devolve_so_o_nome(pastas: tuple[Path, Path]) -> None:
    permitida, _ = pastas
    outlook = OutlookFalso()
    registro = _registro(permitida, outlook)

    resultado = _enviar(registro, contact="ana", subject="Oi", body="Tudo bem?")
    assert outlook.enviados == [("ana@exemplo.com", "Oi", "Tudo bem?", None)]
    assert resultado == "e-mail enviado para Ana Souza"
    assert "@" not in resultado


def test_anexo_de_pasta_permitida_e_enviado(pastas: tuple[Path, Path]) -> None:
    permitida, _ = pastas
    outlook = OutlookFalso()
    registro = _registro(permitida, outlook)

    _enviar(registro, contact="bruno", subject="Proposta", body="Segue", attachment="proposta.docx")
    assert outlook.enviados[0][3] == str((permitida / "proposta.docx").resolve())


@pytest.mark.parametrize("anexo", ["../fora/segredo.pdf", "instalador.exe"])
def test_anexo_fora_da_pasta_ou_executavel_e_recusado(
    pastas: tuple[Path, Path], anexo: str
) -> None:
    permitida, _ = pastas
    outlook = OutlookFalso()
    registro = _registro(permitida, outlook)

    with pytest.raises(ToolError):
        _enviar(registro, contact="bruno", subject="x", body="y", attachment=anexo)
    assert outlook.enviados == []


def test_sem_outlook_classico_devolve_a_mensagem_definida(pastas: tuple[Path, Path]) -> None:
    permitida, _ = pastas
    registro = _registro(permitida, OutlookFalso(classico=False))

    with pytest.raises(ToolError) as erro:
        _enviar(registro, contact="ana", subject="x", body="y")
    assert str(erro.value) == NO_CLASSIC_OUTLOOK


def test_contato_sem_email_e_recusado(pastas: tuple[Path, Path]) -> None:
    permitida, _ = pastas
    outlook = OutlookFalso()
    registro = _registro(permitida, outlook)

    with pytest.raises(ToolError, match="contato sem e-mail"):
        _enviar(registro, contact="carla", subject="x", body="y")
    assert outlook.enviados == []


def test_assunto_longo_e_recusado(pastas: tuple[Path, Path]) -> None:
    permitida, _ = pastas
    outlook = OutlookFalso()
    registro = _registro(permitida, outlook)

    with pytest.raises(ToolError, match="assunto acima"):
        _enviar(registro, contact="ana", subject="x" * 201, body="y")
    assert outlook.enviados == []


def test_envio_precisa_de_confirmacao(pastas: tuple[Path, Path]) -> None:
    permitida, _ = pastas
    registro = ToolRegistry()
    build_outlook_tools(registro, [permitida], backend=OutlookFalso())
    with pytest.raises(ToolError, match="confirmação"):
        registro.call("send_email", {"contact": "ana", "subject": "x", "body": "y"})
