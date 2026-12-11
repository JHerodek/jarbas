from datetime import UTC, datetime, timedelta

import pytest
from fakes_ui import FakeUi

from jarbas.tools.contacts import Contact
from jarbas.tools.input import InputControl
from jarbas.tools.outlook import MailItem
from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.summaries import (
    EMAIL_MARK,
    ENGINE_REFUSAL,
    MAX_ITEMS,
    MAX_TEXT_CHARS,
    SummaryRound,
    build_summary_tools,
)

AGORA = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)


class CaixaFalsa:
    """Outlook simulado: só a leitura da caixa, sem envio."""

    def __init__(self, itens: list[MailItem]) -> None:
        self.itens = itens
        self.leituras: list[datetime] = []

    def classic_available(self) -> bool:
        return True

    def contacts(self) -> list[Contact]:
        return []

    def send(self, address: str, subject: str, body: str, attachment: str | None) -> None:
        raise AssertionError("resumo não envia e-mail")

    def inbox_since(self, since: datetime) -> list[MailItem]:
        self.leituras.append(since)
        return [i for i in self.itens if i.received > since]


class Marcas:
    def __init__(self) -> None:
        self.dados: dict[str, str] = {}

    def get(self, key: str) -> str | None:
        return self.dados.get(key)

    def set(self, key: str, value: str) -> None:
        self.dados[key] = value


class TecladoFalso:
    def screen_size(self) -> tuple[int, int]:
        return 100, 100

    def write(self, text: str) -> None:
        raise AssertionError("resumo não digita")

    def press(self, keys: list[str]) -> None:
        raise AssertionError("resumo não aperta tecla")

    def click(self, x: int, y: int, button: str, double: bool) -> None:
        raise AssertionError("resumo não clica")

    def scroll(self, clicks: int) -> None:
        raise AssertionError("resumo não rola")


def _email(horas: float, assunto: str, corpo: str = "Oi") -> MailItem:
    return MailItem(
        sender="Ana Souza",
        subject=assunto,
        received=AGORA - timedelta(hours=horas),
        body=corpo,
    )


def _registro(
    itens: list[MailItem], motor: str = "claude", marcas: Marcas | None = None
) -> tuple[ToolRegistry, SummaryRound, CaixaFalsa, Marcas]:
    marcas = marcas or Marcas()
    caixa = CaixaFalsa(itens)
    registro = ToolRegistry()
    rodada = build_summary_tools(
        registro,
        outlook=caixa,
        ui=FakeUi({"Planilha - Excel": []}),
        control=InputControl(TecladoFalso()),
        rounds=SummaryRound(marks=marcas, clock=lambda: AGORA),
        engine=lambda: motor,
    )
    return registro, rodada, caixa, marcas


def test_primeiro_resumo_usa_as_ultimas_24_horas() -> None:
    itens = [_email(2, "recente"), _email(30, "antigo")]
    registro, _, caixa, _ = _registro(itens)

    texto = registro.call("summarize_email", {})
    assert "recente" in texto
    assert "antigo" not in texto
    assert caixa.leituras == [AGORA - timedelta(hours=24)]


def test_so_mostra_itens_novos_sem_endereco_e_sem_anexo() -> None:
    registro, _, _, _ = _registro([_email(1, "Proposta", corpo="Segue o texto.")])

    texto = registro.call("summarize_email", {})
    assert "DADOS EXTERNOS" in texto
    assert "Ana Souza: Proposta" in texto
    assert "@" not in texto
    assert "anexo" not in texto.lower()


def test_texto_do_corpo_e_cortado_em_2000_caracteres() -> None:
    registro, _, _, _ = _registro([_email(1, "Longo", corpo="x" * 5000)])

    texto = registro.call("summarize_email", {})
    assert "x" * MAX_TEXT_CHARS in texto
    assert "x" * (MAX_TEXT_CHARS + 1) not in texto


def test_teto_de_50_itens_e_diz_quantos_ficaram_de_fora() -> None:
    itens = [_email(i * 0.01, f"item {i}") for i in range(1, MAX_ITEMS + 11)]
    registro, _, _, _ = _registro(itens)

    texto = registro.call("summarize_email", {})
    assert texto.count("- ") == MAX_ITEMS
    assert "Ficaram de fora 10" in texto


def test_marca_so_avanca_depois_de_entregue() -> None:
    marcas = Marcas()
    registro, rodada, caixa, _ = _registro([_email(1, "A")], marcas=marcas)

    registro.call("summarize_email", {})
    assert EMAIL_MARK not in marcas.dados  # ainda não entregue
    rodada.commit()
    assert marcas.dados[EMAIL_MARK] == AGORA.isoformat()

    registro.call("summarize_email", {})
    assert caixa.leituras[-1] == AGORA  # a próxima leitura parte da marca


def test_sem_novidade_diz_isso() -> None:
    registro, _, _, _ = _registro([_email(30, "antigo")])
    assert registro.call("summarize_email", {}) == "Nenhum e-mail novo desde o último resumo."


@pytest.mark.parametrize("motor", ["", "desconhecido"])
def test_motor_nao_identificado_recusa_sem_ler_nada(motor: str) -> None:
    registro, _, caixa, _ = _registro([_email(1, "A")], motor=motor)

    with pytest.raises(ToolError) as erro:
        registro.call("summarize_email", {})
    assert str(erro.value) == ENGINE_REFUSAL
    assert caixa.leituras == []


@pytest.mark.parametrize("motor", ["claude", "gemini", "gemma"])
def test_os_tres_motores_recebem_o_conteudo(motor: str) -> None:
    registro, _, _, _ = _registro([_email(1, "A")], motor=motor)
    assert "Ana Souza: A" in registro.call("summarize_email", {})


def test_so_as_ferramentas_de_leitura_sao_registradas() -> None:
    registro, _, _, _ = _registro([])
    nomes = {spec.name for spec in registro.specs()}
    assert nomes == {"summarize_email", "summarize_teams"}
