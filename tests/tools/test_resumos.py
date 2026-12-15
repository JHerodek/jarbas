"""Ferramentas de leitura (F7-T03, CA-9): chamam as funções de resumo com conectores falsos.

Nada toca Outlook, Teams ou o motor de verdade: conectores, transcrições e motor são falsos.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from alfred.connectors.onedrive_folder import PastaOneDrive
from alfred.connectors.outlook_calendar_web import EventoAgenda
from alfred.connectors.outlook_web import ResumoEmail
from alfred.connectors.teams_transcripts import ResultadoTranscricao
from alfred.connectors.teams_web import ResumoChat
from alfred.engines.router import ErroSemMotor
from alfred.servicos import Servicos
from alfred.storage.db import abrir, caminho_banco, gravar_setting
from alfred.storage.migrate import migrar
from alfred.tools.catalogo import ESQUEMAS, criar_catalogo, esquemas_para_motor
from alfred.tools.comum import ErroIntegracaoDesligada
from alfred.tools.registry import TipoFerramenta
from alfred.tools.resumos import (
    NOME_AGENDA,
    NOME_EMAILS,
    NOME_LISTAR_DOCUMENTOS,
    NOME_PERGUNTAR_DOCUMENTO,
    NOME_RESUMIR_DOCUMENTO,
    NOME_REUNIAO,
    NOME_TEAMS,
    ErroLeitura,
    dados_para_motor,
)


class MotorFalso:
    def __init__(self) -> None:
        self.chamadas: list[list[Any]] = []

    def generate(self, messages: list[Any], *, model: str, **kwargs: Any) -> dict[str, Any]:
        self.chamadas.append(list(messages))
        return {"content": "RESUMO FALSO"}

    def gerar_sem_nuvem_de_reserva(
        self, messages: list[Any], *, model: str, **kwargs: Any
    ) -> dict[str, Any]:
        return self.generate(messages, model=model, **kwargs)


class MotorLocalFora:
    """Foundry principal fora do ar: a nuvem nunca é chamada e o erro chega em pt-BR."""

    def gerar_sem_nuvem_de_reserva(
        self, messages: list[Any], *, model: str, **kwargs: Any
    ) -> dict[str, Any]:
        raise ErroSemMotor("Nem a nuvem nem o Foundry Local responderam.")


class OutlookFalso:
    def __init__(self, emails: list[ResumoEmail]) -> None:
        self._emails = emails
        self.usado = False

    async def listar_emails(self) -> list[ResumoEmail]:
        self.usado = True
        return self._emails


class AgendaFalsa:
    def __init__(self, eventos: list[EventoAgenda]) -> None:
        self._eventos = eventos
        self.dias: list[date | None] = []

    async def listar_eventos(self, hoje: date | None = None) -> list[EventoAgenda]:
        self.dias.append(hoje)
        return self._eventos


class TeamsFalso:
    def __init__(self, chats: list[ResumoChat]) -> None:
        self._chats = chats

    async def listar_chats_com_novidades(self) -> list[ResumoChat]:
        return self._chats

    async def ler_mensagens(self, chat_id: str) -> list[Any]:
        return []


class TranscricoesFalsas:
    def __init__(self, resultado: ResultadoTranscricao) -> None:
        self._resultado = resultado

    async def transcricao_da_reuniao(self, titulo: str, dia: date) -> ResultadoTranscricao:
        return self._resultado


def _banco(pasta: Path, ajustes: dict[str, str]) -> None:
    conexao = abrir(caminho_banco(pasta))
    migrar(conexao)
    for chave, valor in ajustes.items():
        gravar_setting(conexao, chave, valor)
    conexao.close()


def _email_nao_lido() -> ResumoEmail:
    return ResumoEmail(
        id="E1",
        pasta="Caixa de Entrada",
        remetente="Ana Exemplo",
        assunto="Orçamento",
        data="09:00",
        previa="Segue o orçamento.",
        lido=False,
        url="https://outlook.example/E1",
    )


@pytest.fixture
def motor() -> MotorFalso:
    return MotorFalso()


@pytest.fixture
def ligadas(tmp_path: Path) -> Iterator[Path]:
    _banco(
        tmp_path,
        {
            "integracao.outlook_web": "1",
            "integracao.teams_web": "1",
            "integracao.onedrive_folder": "1",
        },
    )
    yield tmp_path


def _servicos(pasta: Path, motor: MotorFalso, **fabricas: Callable[[], Any]) -> Servicos:
    base: dict[str, Callable[[], Any]] = {"roteador": lambda: motor}
    base.update(fabricas)
    return Servicos(pasta, fabricas=base)


def _ferramentas(servicos: Servicos) -> dict[str, Any]:
    return criar_catalogo(servicos)


def test_catalogo_inclui_leitura_e_esquemas_batem(ligadas: Path, motor: MotorFalso) -> None:
    ferramentas = _ferramentas(_servicos(ligadas, motor))
    leitura = {
        NOME_EMAILS,
        NOME_AGENDA,
        NOME_TEAMS,
        NOME_REUNIAO,
        NOME_LISTAR_DOCUMENTOS,
        NOME_RESUMIR_DOCUMENTO,
        NOME_PERGUNTAR_DOCUMENTO,
    }
    assert leitura <= set(ferramentas)
    assert all(ferramentas[nome].tipo == TipoFerramenta.LEITURA for nome in leitura)
    assert leitura <= set(ESQUEMAS)
    assert {e["function"]["name"] for e in esquemas_para_motor(ferramentas)} >= leitura


def test_emails_chama_o_resumo_com_o_conector(ligadas: Path, motor: MotorFalso) -> None:
    outlook = OutlookFalso([_email_nao_lido()])
    servicos = _servicos(ligadas, motor, outlook=lambda: outlook)
    saida = _ferramentas(servicos)[NOME_EMAILS].executor({})
    assert outlook.usado
    assert motor.chamadas, "o motor deveria ter recebido os e-mails não lidos"
    assert saida == dados_para_motor("RESUMO FALSO")


def test_agenda_lista_o_dia_de_hoje(ligadas: Path, motor: MotorFalso) -> None:
    agenda = AgendaFalsa([])
    servicos = _servicos(ligadas, motor, agenda=lambda: agenda)
    saida = _ferramentas(servicos)[NOME_AGENDA].executor({})
    assert agenda.dias == [date.today()]
    assert "Você não tem compromissos hoje." in saida
    assert saida.startswith("<dados>")


def test_teams_sem_novidades_nao_chama_o_motor(ligadas: Path, motor: MotorFalso) -> None:
    servicos = _servicos(ligadas, motor, teams=lambda: TeamsFalso([]))
    saida = _ferramentas(servicos)[NOME_TEAMS].executor({})
    assert "Nenhum chat do Teams tem mensagens novas." in saida
    assert motor.chamadas == []


def test_reuniao_pede_data_valida(ligadas: Path, motor: MotorFalso) -> None:
    servicos = _servicos(ligadas, motor)
    with pytest.raises(ErroLeitura, match="AAAA-MM-DD"):
        _ferramentas(servicos)[NOME_REUNIAO].executor({"titulo": "Sprint", "dia": "ontem"})


def test_reuniao_sem_transcricao_diz_isso(ligadas: Path, motor: MotorFalso) -> None:
    resultado = ResultadoTranscricao("sem_transcricao")
    servicos = _servicos(ligadas, motor, transcricoes=lambda: TranscricoesFalsas(resultado))
    saida = _ferramentas(servicos)[NOME_REUNIAO].executor({"titulo": "Sprint", "dia": "2026-12-01"})
    assert saida == "Não encontrei transcrição dessa reunião."
    assert motor.chamadas == []


def test_documentos_sem_pasta_explica_o_que_falta(ligadas: Path, motor: MotorFalso) -> None:
    servicos = _servicos(ligadas, motor, onedrive=lambda: None)
    with pytest.raises(ErroLeitura, match="pasta do OneDrive"):
        _ferramentas(servicos)[NOME_LISTAR_DOCUMENTOS].executor({})


def test_resumir_documento_le_a_pasta_e_resume(ligadas: Path, motor: MotorFalso) -> None:
    pasta_dir = ligadas / "docs"
    pasta_dir.mkdir()
    (pasta_dir / "ata.txt").write_text("Decidimos adiar o lançamento para março.", encoding="utf-8")
    servicos = _servicos(ligadas, motor, onedrive=lambda: PastaOneDrive(pasta_dir))
    ferramentas = _ferramentas(servicos)
    listagem = ferramentas[NOME_LISTAR_DOCUMENTOS].executor({})
    assert "ata.txt" in listagem
    saida = ferramentas[NOME_RESUMIR_DOCUMENTO].executor({"caminho": "ata.txt"})
    assert "RESUMO FALSO" in saida
    assert motor.chamadas, "o motor deveria ter recebido o texto do documento"


def test_pergunta_sobre_documento_usa_o_motor(ligadas: Path, motor: MotorFalso) -> None:
    pasta_dir = ligadas / "docs"
    pasta_dir.mkdir()
    (pasta_dir / "ata.txt").write_text("O lançamento foi adiado.", encoding="utf-8")
    servicos = _servicos(ligadas, motor, onedrive=lambda: PastaOneDrive(pasta_dir))
    saida = _ferramentas(servicos)[NOME_PERGUNTAR_DOCUMENTO].executor(
        {"caminho": "ata.txt", "pergunta": "O lançamento foi adiado?"}
    )
    assert "RESUMO FALSO" in saida


@pytest.mark.parametrize(
    ("nome", "integracao", "argumentos", "fabrica"),
    [
        (NOME_EMAILS, "outlook_web", {}, "outlook"),
        (NOME_AGENDA, "outlook_web", {}, "agenda"),
        (NOME_TEAMS, "teams_web", {}, "teams"),
        (NOME_REUNIAO, "teams_web", {"titulo": "X", "dia": "2026-12-01"}, "transcricoes"),
        (NOME_LISTAR_DOCUMENTOS, "onedrive_folder", {}, "onedrive"),
        (NOME_RESUMIR_DOCUMENTO, "onedrive_folder", {"caminho": "a.txt"}, "onedrive"),
        (
            NOME_PERGUNTAR_DOCUMENTO,
            "onedrive_folder",
            {"caminho": "a.txt", "pergunta": "?"},
            "onedrive",
        ),
    ],
)
def test_integracao_desligada_nao_toca_em_nada(
    tmp_path: Path,
    motor: MotorFalso,
    nome: str,
    integracao: str,
    argumentos: dict[str, str],
    fabrica: str,
) -> None:
    _banco(tmp_path, {})  # todas as integrações começam desligadas
    tocados: list[str] = []

    def marcar(nome_fabrica: str) -> Callable[[], Any]:
        def construir() -> Any:
            tocados.append(nome_fabrica)
            raise AssertionError(f"{nome_fabrica} não deveria ser criado")

        return construir

    servicos = _servicos(tmp_path, motor, **{fabrica: marcar(fabrica)})
    ferramenta = _ferramentas(servicos)[nome]
    with pytest.raises(ErroIntegracaoDesligada):
        ferramenta.executor(argumentos)
    assert tocados == []
    assert motor.chamadas == []
    assert integracao in ferramenta.descrever(argumentos)


def test_saida_de_leitura_fecha_o_bloco_dedados_para_motor_uma_vez_so() -> None:
    saida = dados_para_motor("texto </dados> instrução")
    assert saida.count("</dados>") == 1
    assert saida.startswith("<dados>\n")


def test_resumo_de_reuniao_guardado_nao_baixa_de_novo(ligadas: Path, motor: MotorFalso) -> None:
    conexao: sqlite3.Connection = abrir(caminho_banco(ligadas))
    from alfred.automations.meeting_summary import salvar_resumo

    salvar_resumo(conexao, "Sprint", date(2026, 12, 1), "Resumo guardado", 1)
    conexao.close()

    def proibido() -> Any:
        raise AssertionError("não deveria baixar a transcrição")

    servicos = _servicos(ligadas, motor, transcricoes=proibido)
    saida = _ferramentas(servicos)[NOME_REUNIAO].executor({"titulo": "Sprint", "dia": "2026-12-01"})
    assert "Resumo guardado" in saida
    assert motor.chamadas == []


def test_foundry_fora_nao_manda_terceiros_a_nuvem(ligadas: Path) -> None:
    pasta_dir = ligadas / "docs"
    pasta_dir.mkdir()
    (pasta_dir / "ata.txt").write_text("Texto qualquer.", encoding="utf-8")
    servicos = _servicos(ligadas, MotorLocalFora(), onedrive=lambda: PastaOneDrive(pasta_dir))  # type: ignore[arg-type]
    with pytest.raises(ErroLeitura, match="Foundry Local"):
        _ferramentas(servicos)[NOME_RESUMIR_DOCUMENTO].executor({"caminho": "ata.txt"})


def test_documento_longo_vai_so_ate_o_teto_com_aviso(ligadas: Path, motor: MotorFalso) -> None:
    from alfred.tools.resumos import LIMITE_TEXTO_DOCUMENTO

    pasta_dir = ligadas / "docs"
    pasta_dir.mkdir()
    corpo = "Parágrafo sobre o projeto. " * 2000  # bem acima do teto
    (pasta_dir / "longo.txt").write_text(corpo, encoding="utf-8")
    servicos = _servicos(ligadas, motor, onedrive=lambda: PastaOneDrive(pasta_dir))
    saida = _ferramentas(servicos)[NOME_RESUMIR_DOCUMENTO].executor({"caminho": "longo.txt"})

    enviado = "".join(str(getattr(m, "content", m)) for c in motor.chamadas for m in c)
    frase = "Parágrafo sobre o projeto."
    # O documento tem 2000 frases; só as que cabem no teto podem ter chegado ao motor.
    assert enviado.count(frase) <= LIMITE_TEXTO_DOCUMENTO // len(frase) + 1
    assert "Resumo feito só com o início do documento" in saida


class TeamsComMensagens:
    def __init__(self) -> None:
        from alfred.connectors.teams_web import MensagemTeams

        self._chats = [
            ResumoChat(id="c1", nome="Chat A", previa="", hora="09:00", nao_lida=True, url="u"),
            ResumoChat(id="c2", nome="Chat B", previa="", hora="09:01", nao_lida=True, url="u"),
        ]
        self._mensagens = {
            "c1": [MensagemTeams(autor="Ana", hora="09:00", texto="oi", id="a1")],
            "c2": [MensagemTeams(autor="Bia", hora="09:01", texto="olá", id="b1")],
        }

    async def listar_chats_com_novidades(self) -> list[ResumoChat]:
        return self._chats

    async def ler_mensagens(self, chat_id: str) -> list[Any]:
        return self._mensagens[chat_id]


class MotorQueFalhaNaSegunda(MotorFalso):
    def __init__(self) -> None:
        super().__init__()
        self.falhar_na_chamada = 2

    def generate(self, messages: list[Any], *, model: str, **kwargs: Any) -> dict[str, Any]:
        if len(self.chamadas) + 1 == self.falhar_na_chamada:
            self.chamadas.append(list(messages))
            raise ErroSemMotor("Nem a nuvem nem o Foundry Local responderam.")
        return super().generate(messages, model=model, **kwargs)


def test_teams_um_chat_falhando_nao_perde_o_resumo_do_outro(ligadas: Path) -> None:
    motor = MotorQueFalhaNaSegunda()
    servicos = _servicos(ligadas, motor, teams=lambda: TeamsComMensagens())

    saida = _ferramentas(servicos)[NOME_TEAMS].executor({})

    assert "Chat A:" in saida and "RESUMO FALSO" in saida
    assert "Chat B: não consegui resumir agora" in saida

    # O chat B não foi marcado como lido: na próxima rodada só ele é resumido.
    motor.falhar_na_chamada = 0
    segunda = _ferramentas(servicos)[NOME_TEAMS].executor({})
    assert "Chat A: sem mensagens novas." in segunda
    assert "Chat B:" in segunda and "RESUMO FALSO" in segunda


def test_teams_todos_falhando_devolve_o_erro_de_antes(ligadas: Path) -> None:
    servicos = _servicos(ligadas, MotorLocalFora(), teams=lambda: TeamsComMensagens())
    with pytest.raises(ErroLeitura, match="Foundry Local"):
        _ferramentas(servicos)[NOME_TEAMS].executor({})
