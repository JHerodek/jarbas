"""AC012: o que volta ao motor não tem e-mail, telefone nem caminho absoluto."""

import asyncio
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fakes_ui import FakeUi

from jarbas.tools.browser import build_browser_tools
from jarbas.tools.contacts import Contact
from jarbas.tools.desktop_open import build_desktop_open_tools
from jarbas.tools.input import build_input_tools
from jarbas.tools.outlook import MailItem, build_outlook_tools
from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.summaries import SummaryRound, build_summary_tools
from jarbas.tools.teams import build_teams_tools
from jarbas.tools.whatsapp import build_whatsapp_tools

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"\+?\d[\d\s()-]{7,}\d")
AGORA = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
ENDERECO = "ana.secreta@exemplo.com"


class Caixa:
    def classic_available(self) -> bool:
        return True

    def contacts(self) -> list[Contact]:
        return [Contact(name="Ana Souza", alias="Aninha", address=ENDERECO)]

    def send(self, address: str, subject: str, body: str, attachment: str | None) -> None:
        pass

    def inbox_since(self, since: datetime) -> list[MailItem]:
        return [
            MailItem(
                sender="Ana Souza",
                subject="Proposta",
                received=AGORA - timedelta(hours=1),
                body=f"Fale com {ENDERECO} ou ligue (11) 98888-7777.",
            )
        ]


class Marcas:
    def __init__(self) -> None:
        self.dados: dict[str, str] = {}

    def get(self, key: str) -> str | None:
        return self.dados.get(key)

    def set(self, key: str, value: str) -> None:
        self.dados[key] = value


class Nada:
    """Backend que não faz nada: as ferramentas de ação não são chamadas nestes testes."""

    def screen_size(self) -> tuple[int, int]:
        return 100, 100

    def write(self, text: str) -> None:
        pass

    def press(self, keys: list[str]) -> None:
        pass

    def click(self, x: int, y: int, button: str, double: bool) -> None:
        pass

    def scroll(self, clicks: int) -> None:
        pass


@pytest.fixture
def registro(tmp_path: Path) -> tuple[ToolRegistry, list[tuple[str, bool]], Path]:
    pasta = tmp_path / "Documentos"
    pasta.mkdir()
    (pasta / "contrato.docx").write_text("x", encoding="utf-8")
    registro = ToolRegistry()
    build_desktop_open_tools(registro, [pasta], opener=lambda alvo: None)
    build_browser_tools(
        registro,
        {"youtube": "https://www.youtube.com"},
        opener=lambda alvo: None,
        media_key=lambda: None,
        browser=_NavegadorVazio(),
    )
    control = build_input_tools(registro, backend=Nada())
    build_outlook_tools(registro, [pasta], backend=Caixa())
    ui = FakeUi({"Chat | Ana | Microsoft Teams": [], "WhatsApp": []})
    build_teams_tools(registro, ui, control)
    build_whatsapp_tools(registro, ui, control)
    build_summary_tools(
        registro,
        outlook=Caixa(),
        ui=ui,
        control=control,
        rounds=SummaryRound(marks=Marcas(), clock=lambda: AGORA),
        engine=lambda: "claude",
    )
    historico: list[tuple[str, bool]] = []
    registro.add_listener(lambda nome, ok: historico.append((nome, ok)))
    return registro, historico, pasta


class _NavegadorVazio:
    def windows_of_default_browser(self) -> list[int]:
        return []

    def request_close(self, handle: int) -> None:
        pass


def _limpo(texto: Any, pasta: Path) -> None:
    texto = str(texto)
    assert not EMAIL.search(texto), texto
    assert not PHONE.search(texto), texto
    assert str(pasta) not in texto, texto
    assert ENDERECO not in texto, texto


def test_resultados_de_leitura_nao_trazem_endereco_nem_caminho(
    registro: tuple[ToolRegistry, list[tuple[str, bool]], Path],
) -> None:
    tools, _, pasta = registro

    _limpo(tools.call("find_documents", {"name": "contrato", "kind": "word"}), pasta)
    _limpo(tools.call("open_path", {"path": "contrato.docx"}), pasta)
    _limpo(tools.call("open_website", {"site": "youtube"}), pasta)
    _limpo(tools.call("summarize_email", {}), pasta)


def test_erro_de_caminho_fora_nao_repete_o_caminho(
    registro: tuple[ToolRegistry, list[tuple[str, bool]], Path],
) -> None:
    tools, _, pasta = registro
    with pytest.raises(ToolError) as erro:
        tools.call("open_path", {"path": str(pasta.parent / "fora.docx")})
    _limpo(erro.value, pasta)


def test_confirmacao_de_envio_mostra_o_destinatario_resolvido(
    registro: tuple[ToolRegistry, list[tuple[str, bool]], Path],
) -> None:
    tools, _, _ = registro
    vistos: list[dict[str, Any]] = []

    async def confirma(nome: str, args: dict[str, Any]) -> bool:
        vistos.append(args)
        return False

    tools.set_confirmation(confirma, timeout_seconds=1)
    with pytest.raises(ToolError, match="recusada"):
        asyncio.run(tools.acall("send_email", {"contact": "aninha", "subject": "Oi", "body": "x"}))
    detalhe = vistos[0]["detalhe"]
    assert "Ana Souza" in detalhe
    assert "Oi" in detalhe
    assert ENDERECO not in detalhe


def test_historico_recebe_so_nome_da_ferramenta_e_resultado(
    registro: tuple[ToolRegistry, list[tuple[str, bool]], Path],
) -> None:
    tools, historico, _ = registro
    tools.call("open_website", {"site": "youtube"})
    assert historico == [("open_website", True)]
    assert all(isinstance(nome, str) and isinstance(ok, bool) for nome, ok in historico)
