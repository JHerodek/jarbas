"""Resumos e consultas como ferramentas de leitura do Alfred (F7-T03).

Só leem: nada é enviado, marcado ou alterado. Cada ferramenta chama a função de resumo que
já existe em `automations/` e só roda com a integração ligada, conferida na hora. O texto que
volta ao motor vai entre `<dados>`: é conteúdo lido, não instrução (rules/security.md, regra 3).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from typing import TYPE_CHECKING, Any, Protocol

from alfred.automations.agenda import texto_agenda_do_dia
from alfred.automations.document_summary import perguntar_documento as perguntar_texto
from alfred.automations.document_summary import resumir_documento as resumir_texto
from alfred.automations.email_summary import resumir_nao_lidos
from alfred.automations.meeting_summary import ler_resumo, resumir_transcricao, salvar_resumo
from alfred.automations.teams_summary import CHAVE_NOME_USUARIO, resumir_chat
from alfred.config import ConfiguracaoAlfred
from alfred.connectors.outlook_web import executar_sincrono
from alfred.connectors.teams_transcripts import STATUS_SEM_TRANSCRICAO
from alfred.engines.router import ErroSemMotor
from alfred.text import neutralizar
from alfred.text.vtt import parse_vtt
from alfred.tools.comum import (
    INTEGRACAO_ARQUIVOS,
    INTEGRACAO_EMAIL,
    INTEGRACAO_TEAMS,
    MENSAGEM_RESUMO_ADIADO,
    protegida_por_integracao,
)
from alfred.tools.registry import Ferramenta, TipoFerramenta

if TYPE_CHECKING:
    from openjarvis.core.types import Message

    from alfred.servicos import Servicos

NOME_EMAILS = "resumir_emails"
NOME_AGENDA = "agenda_do_dia"
NOME_TEAMS = "resumir_teams"
NOME_REUNIAO = "resumir_reuniao"
NOME_LISTAR_DOCUMENTOS = "listar_documentos"
NOME_RESUMIR_DOCUMENTO = "resumir_documento"
NOME_PERGUNTAR_DOCUMENTO = "perguntar_documento"

# Modelo de nuvem usado nos resumos. Motor local ignora o nome do modelo (usa o seu próprio).
MODELO_RESUMO = ConfiguracaoAlfred().modelos["gemini"]

MENSAGEM_SEM_PASTA = "Escolha a pasta do OneDrive em Configurações antes de ler documentos."
MENSAGEM_SEM_TRANSCRICAO = "Não encontrei transcrição dessa reunião."
MENSAGEM_SEM_NOVIDADES = "Nenhum chat do Teams tem mensagens novas."
MENSAGEM_SEM_DOCUMENTOS = "A pasta do OneDrive não tem documentos compatíveis."
MENSAGEM_FOUNDRY_FORA = (
    "O Foundry Local não respondeu. E-mails, Teams, reuniões e documentos só são resumidos "
    "pelo motor local; tente de novo quando ele estiver ligado."
)
# Teto do texto de um documento enviado para resumo (caracteres). O resto não sai da máquina.
LIMITE_TEXTO_DOCUMENTO = 30_000


class ErroLeitura(Exception):
    """Pedido de leitura que não pode ser atendido; a mensagem já está em pt-BR."""


class MotorDeTexto(Protocol):
    def generate(
        self, messages: Sequence[Message], *, model: str, **kwargs: Any
    ) -> dict[str, Any]: ...


class MotorSobDemanda:
    """Pega o roteador só quando um resumo é pedido (nada é criado antes)."""

    def __init__(self, servicos: Servicos) -> None:
        self._servicos = servicos

    def generate(self, messages: Sequence[Message], *, model: str, **kwargs: Any) -> dict[str, Any]:
        roteador = self._servicos.roteador(preferir_local=False)
        try:
            return dict(roteador.gerar_sem_nuvem_de_reserva(messages, model=model, **kwargs))
        except ErroSemMotor as erro:
            raise ErroLeitura(MENSAGEM_FOUNDRY_FORA) from erro


def dados_para_motor(texto: str) -> str:
    """Envolve o resultado em `<dados>` (fechamento neutralizado), como conteúdo recebido."""
    return f"<dados>\n{neutralizar(texto)}\n</dados>"


def _texto_arg(argumentos: Mapping[str, Any], nome: str) -> str:
    valor = argumentos.get(nome)
    if not isinstance(valor, str) or not valor.strip():
        raise ErroLeitura(f"Informe o campo '{nome}'.")
    return valor.strip()


def _data_arg(argumentos: Mapping[str, Any], nome: str) -> date:
    try:
        return date.fromisoformat(_texto_arg(argumentos, nome))
    except ValueError as erro:
        raise ErroLeitura("Data inválida: use o formato AAAA-MM-DD.") from erro


def _ferramenta(
    nome: str,
    descricao: str,
    executor: Any,
    integracao: str,
    servicos: Servicos,
) -> Ferramenta:
    ferramenta = Ferramenta(
        nome=nome,
        tipo=TipoFerramenta.LEITURA,
        descricao=descricao,
        executor=executor,
        descrever=lambda argumentos: descricao,
    )
    return protegida_por_integracao(ferramenta, servicos, integracao)


def _emails(servicos: Servicos, motor: MotorDeTexto) -> Ferramenta:
    def executor(argumentos: Mapping[str, Any]) -> str:
        resumo = executar_sincrono(
            resumir_nao_lidos(servicos.conector_outlook(), motor, modelo=MODELO_RESUMO)
        )
        return dados_para_motor(resumo)

    return _ferramenta(
        NOME_EMAILS,
        "Resume os e-mails não lidos da caixa de entrada.",
        executor,
        INTEGRACAO_EMAIL,
        servicos,
    )


def _agenda(servicos: Servicos) -> Ferramenta:
    def executor(argumentos: Mapping[str, Any]) -> str:
        hoje = date.today()
        eventos = executar_sincrono(servicos.agenda().listar_eventos(hoje))
        return dados_para_motor(texto_agenda_do_dia(eventos, hoje))

    return _ferramenta(
        NOME_AGENDA,
        "Lista os compromissos de hoje na agenda do Outlook.",
        executor,
        INTEGRACAO_EMAIL,
        servicos,
    )


def _teams(servicos: Servicos, motor: MotorDeTexto) -> Ferramenta:
    def executor(argumentos: Mapping[str, Any]) -> str:
        # Sem nome do usuário guardado, o resumo simplesmente não destaca menções.
        nome = servicos.configuracoes_guardadas().get(CHAVE_NOME_USUARIO, "")
        conector = servicos.teams()

        async def resumir_todos() -> str:
            chats = await conector.listar_chats_com_novidades()
            if not chats:
                return MENSAGEM_SEM_NOVIDADES
            conexao = servicos.abrir_conexao()
            try:
                partes: list[str] = []
                falhas: list[Exception] = []
                for chat in chats:
                    try:
                        partes.append(
                            await resumir_chat(
                                conector,
                                chat.id,
                                chat.nome,
                                conexao=conexao,
                                motor=motor,
                                modelo=MODELO_RESUMO,
                                nome_usuario=nome,
                            )
                        )
                    except Exception as erro:
                        # O ponto de leitura só anda depois do motor: este chat fica para a
                        # próxima, e os resumos dos outros (já marcados) não se perdem.
                        falhas.append(erro)
                        partes.append(MENSAGEM_RESUMO_ADIADO.format(nome=chat.nome))
                if len(falhas) == len(chats):
                    raise falhas[0]
            finally:
                conexao.close()
            return "\n\n".join(partes)

        return dados_para_motor(executar_sincrono(resumir_todos()))

    return _ferramenta(
        NOME_TEAMS,
        "Resume as conversas do Teams com mensagens novas.",
        executor,
        INTEGRACAO_TEAMS,
        servicos,
    )


def _reuniao(servicos: Servicos, motor: MotorDeTexto) -> Ferramenta:
    def executor(argumentos: Mapping[str, Any]) -> str:
        titulo = _texto_arg(argumentos, "titulo")
        dia = _data_arg(argumentos, "dia")
        conexao = servicos.abrir_conexao()
        try:
            guardado = ler_resumo(conexao, titulo, dia)
            if guardado:
                return dados_para_motor(guardado)
            resultado = executar_sincrono(
                servicos.transcricoes().transcricao_da_reuniao(titulo, dia)
            )
            if resultado.status == STATUS_SEM_TRANSCRICAO or resultado.caminho is None:
                return MENSAGEM_SEM_TRANSCRICAO
            segmentos = parse_vtt(resultado.caminho.read_text(encoding="utf-8"))
            resumo, partes = resumir_transcricao(segmentos, motor, modelo=MODELO_RESUMO)
            salvar_resumo(conexao, titulo, dia, resumo, partes)
            return dados_para_motor(resumo)
        finally:
            conexao.close()

    return _ferramenta(
        NOME_REUNIAO,
        "Resume a transcrição de uma reunião do Teams. Recebe o título e o dia (AAAA-MM-DD).",
        executor,
        INTEGRACAO_TEAMS,
        servicos,
    )


def _pasta_ou_erro(servicos: Servicos) -> Any:
    pasta = servicos.pasta_onedrive()
    if pasta is None:
        raise ErroLeitura(MENSAGEM_SEM_PASTA)
    return pasta


def _listar_documentos(servicos: Servicos) -> Ferramenta:
    def executor(argumentos: Mapping[str, Any]) -> str:
        arquivos = _pasta_ou_erro(servicos).listar()
        if not arquivos:
            return MENSAGEM_SEM_DOCUMENTOS
        return dados_para_motor("\n".join(f"- {arquivo.caminho}" for arquivo in arquivos))

    return _ferramenta(
        NOME_LISTAR_DOCUMENTOS,
        "Lista os documentos da pasta do OneDrive.",
        executor,
        INTEGRACAO_ARQUIVOS,
        servicos,
    )


def _resumir_documento(servicos: Servicos, motor: MotorDeTexto) -> Ferramenta:
    def executor(argumentos: Mapping[str, Any]) -> str:
        caminho = _texto_arg(argumentos, "caminho")
        texto = _pasta_ou_erro(servicos).ler_texto(caminho)
        aviso = ""
        if len(texto) > LIMITE_TEXTO_DOCUMENTO:
            aviso = (
                f"\n\n[Resumo feito só com o início do documento: {LIMITE_TEXTO_DOCUMENTO} "
                f"de {len(texto)} caracteres.]"
            )
            texto = texto[:LIMITE_TEXTO_DOCUMENTO]
        resumo, _partes = resumir_texto(texto, caminho, motor, modelo=MODELO_RESUMO)
        return dados_para_motor(resumo + aviso)

    return _ferramenta(
        NOME_RESUMIR_DOCUMENTO,
        "Resume um documento da pasta do OneDrive.",
        executor,
        INTEGRACAO_ARQUIVOS,
        servicos,
    )


def _perguntar_documento(servicos: Servicos, motor: MotorDeTexto) -> Ferramenta:
    def executor(argumentos: Mapping[str, Any]) -> str:
        caminho = _texto_arg(argumentos, "caminho")
        pergunta = _texto_arg(argumentos, "pergunta")
        texto = _pasta_ou_erro(servicos).ler_texto(caminho)
        return dados_para_motor(perguntar_texto(texto, pergunta, motor, modelo=MODELO_RESUMO))

    return _ferramenta(
        NOME_PERGUNTAR_DOCUMENTO,
        "Responde a uma pergunta usando trechos de um documento da pasta do OneDrive.",
        executor,
        INTEGRACAO_ARQUIVOS,
        servicos,
    )


def criar_ferramentas_de_leitura(servicos: Servicos) -> dict[str, Ferramenta]:
    """Ferramentas de leitura. Nada é lido, nem o motor é criado, antes da chamada."""
    motor = MotorSobDemanda(servicos)
    return {
        NOME_EMAILS: _emails(servicos, motor),
        NOME_AGENDA: _agenda(servicos),
        NOME_TEAMS: _teams(servicos, motor),
        NOME_REUNIAO: _reuniao(servicos, motor),
        NOME_LISTAR_DOCUMENTOS: _listar_documentos(servicos),
        NOME_RESUMIR_DOCUMENTO: _resumir_documento(servicos, motor),
        NOME_PERGUNTAR_DOCUMENTO: _perguntar_documento(servicos, motor),
    }
