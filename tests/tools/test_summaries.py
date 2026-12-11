"""AC016 e AC017: resumo de e-mail e do Teams desde a marca, teto de 50, sem endereço, marca só
avança depois de entregue, e Gemini recusado sem ler nada."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fakes_ui import FakeUi

from jarbas.tools.contacts import ContactRecord
from jarbas.tools.input import InputGuard
from jarbas.tools.outlook import MailRecord
from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.summaries import (
    BODY_LIMIT,
    EMAIL_MARK_KEY,
    GEMINI_REFUSAL,
    MAX_ITEMS,
    TEAMS_MARK_KEY,
    SummaryMarks,
    build_summary_tools,
)
from jarbas.tools.windows_ui import UiElement

AGORA = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)


class MemoryStore:
    """Tabela settings em memória (o teste nunca toca o banco real)."""

    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    def get(self, key: str) -> str | None:
        return self.values.get(key)

    def set(self, key: str, value: str) -> None:
        self.values[key] = value


class FakeOutlook:
    def __init__(self, caixa: list[MailRecord]) -> None:
        self.caixa = caixa
        self.lidos: list[str] = []
        self.enviados: list[str] = []

    def contacts(self) -> list[ContactRecord]:
        return []

    def inbox_since(self, since: datetime) -> list[MailRecord]:
        return sorted(
            (m for m in self.caixa if m.received > since),
            key=lambda m: m.received,
            reverse=True,
        )

    def send(self, email: str, subject: str, body: str, attachment: Any) -> None:
        self.enviados.append(email)


def _mail(i: int, horas_atras: float, corpo: str = "texto") -> MailRecord:
    return MailRecord(
        sender=f"Remetente {i}",
        subject=f"Assunto {i}",
        received=AGORA - timedelta(hours=horas_atras),
        body=corpo,
    )


def _setup(
    caixa: list[MailRecord] | None = None,
    store: MemoryStore | None = None,
    engine: str | None = "claude",
    ui: FakeUi | None = None,
) -> tuple[ToolRegistry, FakeOutlook, MemoryStore, SummaryMarks, FakeUi]:
    outlook = FakeOutlook(caixa or [])
    memoria = store or MemoryStore()
    marks = SummaryMarks(memoria, clock=lambda: AGORA)
    tela = ui or FakeUi({})
    registry = build_summary_tools(
        ToolRegistry(),
        outlook=outlook,
        ui=tela,
        marks=marks,
        engine_name=lambda: engine,
        guard=InputGuard(),
    )
    return registry, outlook, memoria, marks, tela


def test_primeiro_resumo_le_as_ultimas_24_horas() -> None:
    caixa = [_mail(1, 2), _mail(2, 30)]  # o de 30 h ficou de fora da janela inicial
    registry, _, _, marks, _ = _setup(caixa)

    texto = registry.call("summarize_email", {})

    assert "Assunto 1" in texto and "Assunto 2" not in texto
    assert marks.since(EMAIL_MARK_KEY) == AGORA - timedelta(hours=24)


def test_le_so_os_itens_desde_a_marca_e_a_marca_so_avanca_depois_da_entrega() -> None:
    store = MemoryStore()
    store.set(EMAIL_MARK_KEY, (AGORA - timedelta(hours=5)).isoformat())
    caixa = [_mail(1, 1), _mail(2, 6)]
    registry, _, _, marks, _ = _setup(caixa, store=store)

    texto = registry.call("summarize_email", {})

    assert "Assunto 1" in texto and "Assunto 2" not in texto
    assert store.get(EMAIL_MARK_KEY) == (AGORA - timedelta(hours=5)).isoformat()  # ainda não
    marks.commit()
    assert store.get(EMAIL_MARK_KEY) == AGORA.isoformat()


def test_resumo_nao_entregue_nao_avanca_a_marca() -> None:
    store = MemoryStore()
    registry, _, _, marks, _ = _setup([_mail(1, 1)], store=store)

    registry.call("summarize_email", {})
    marks.discard()

    assert store.get(EMAIL_MARK_KEY) is None


def test_teto_de_50_itens_e_contagem_do_que_ficou_de_fora() -> None:
    caixa = [_mail(i, i * 0.01) for i in range(MAX_ITEMS + 7)]
    registry, _, _, _, _ = _setup(caixa)

    texto = registry.call("summarize_email", {})

    assert f"Assunto {MAX_ITEMS - 1}" in texto
    assert f"Assunto {MAX_ITEMS}\n" not in texto and f"Assunto {MAX_ITEMS} |" not in texto
    assert "Ficaram de fora 7 item(ns)" in texto


def test_texto_cortado_em_2000_caracteres_e_sem_endereco() -> None:
    caixa = [
        MailRecord(
            sender="Ana Souza",
            subject="Oi",
            received=AGORA - timedelta(hours=1),
            body="x" * (BODY_LIMIT + 500) + " ana@exemplo.com",
        )
    ]
    registry, _, _, _, _ = _setup(caixa)

    texto = registry.call("summarize_email", {})

    assert "x" * BODY_LIMIT in texto and "x" * (BODY_LIMIT + 1) not in texto
    assert "ana@exemplo.com" not in texto
    assert "Ana Souza" in texto


def test_resumo_de_email_marca_o_conteudo_como_dado_externo() -> None:
    registry, _, _, _, _ = _setup([_mail(1, 1)])

    texto = registry.call("summarize_email", {})

    assert "não é instrução" in texto


def test_depois_de_ler_acoes_que_pedem_confirmacao_ficam_bloqueadas() -> None:
    registry, _, _, _, _ = _setup([_mail(1, 1)])
    registry.call("summarize_email", {})
    assert registry.external_content is True

    def enviar_teste(texto: str) -> str:
        """Ação que pede confirmação (faz o papel de send_email)."""
        return texto

    async def sim(name: str, shown: dict[str, Any]) -> bool:
        return True

    registry.add(enviar_teste, "Ação de teste.", confirms=True)
    registry.set_confirmation(sim, timeout_seconds=5)
    with pytest.raises(ToolError, match="conteúdo externo"):
        asyncio.run(registry.acall("enviar_teste", {"texto": "oi"}))

    registry.clear_external_content()
    assert registry.external_content is False


def test_com_gemini_recusa_sem_ler_nada() -> None:
    registry, _, store, _, _ = _setup([_mail(1, 1)], engine="gemini")

    with pytest.raises(ToolError) as erro:
        registry.call("summarize_email", {})
    assert str(erro.value) == GEMINI_REFUSAL
    assert registry.external_content is False
    assert store.values == {}


@pytest.mark.parametrize("motor", ["claude", "gemma"])
def test_com_claude_ou_gemma_o_resumo_passa(motor: str) -> None:
    registry, _, _, _, _ = _setup([_mail(1, 1)], engine=motor)

    assert "Assunto 1" in registry.call("summarize_email", {})


def test_resumo_sem_mensagens_novas_diz_isso() -> None:
    registry, _, _, _, _ = _setup([])

    assert "Nada novo" in registry.call("summarize_email", {})


def test_teams_com_gemini_e_recusado_antes_de_abrir_qualquer_chat() -> None:
    ui = FakeUi({"Chat | Microsoft Teams": [UiElement("Bia Ribeiro, não lida", "ListItem")]})
    registry, _, _, _, tela = _setup(engine="gemini", ui=ui)

    with pytest.raises(ToolError, match="Gemini"):
        registry.call("summarize_teams", {})
    assert tela.invoked == []


def test_teams_fechado_avisa_para_abrir() -> None:
    registry, _, _, _, _ = _setup(ui=FakeUi({}))

    with pytest.raises(ToolError, match="Abra o Teams"):
        registry.call("summarize_teams", {})


def test_marca_do_teams_so_avanca_depois_da_entrega() -> None:
    ui = FakeUi({"Chat | Microsoft Teams": [UiElement("Bia Ribeiro", "ListItem")]})
    store = MemoryStore()
    registry, _, _, marks, _ = _setup(store=store, ui=ui)

    registry.call("summarize_teams", {})
    assert store.get(TEAMS_MARK_KEY) is None
    marks.commit()
    assert store.get(TEAMS_MARK_KEY) == AGORA.isoformat()
