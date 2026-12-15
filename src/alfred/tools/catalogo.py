"""Lista fechada de ferramentas do Alfred, ligada às dependências reais (F7-T02).

Cada ferramenta de integração só roda com a integração ligada na tela: com ela desligada, a
ferramenta devolve "A integração X está desligada" sem tocar no navegador ou na pasta. Os
esquemas (`ESQUEMAS`) são o que o motor recebe em `tools=`, no formato de função da OpenAI.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any

from alfred.tools.comum import (
    INTEGRACAO_ARQUIVOS,
    INTEGRACAO_EMAIL,
    INTEGRACAO_TEAMS,
    INTEGRACAO_WHATSAPP,
    esquema_funcao,
    protegida_por_integracao,
)
from alfred.tools.documents import NOME_FERRAMENTA as NOME_RELATORIO
from alfred.tools.documents import ErroDocumento, criar_ferramenta_relatorio
from alfred.tools.email_reply import (
    NOME_FERRAMENTA as NOME_EMAIL,
)
from alfred.tools.email_reply import (
    abridor_do_outlook,
    criar_ferramenta_responder,
    enviador_do_outlook,
)
from alfred.tools.open_claude import NOME_FERRAMENTA as NOME_ABRIR
from alfred.tools.open_claude import criar_ferramenta_abrir_claude
from alfred.tools.registry import Ferramenta, TipoFerramenta
from alfred.tools.resumos import (
    NOME_AGENDA,
    NOME_EMAILS,
    NOME_LISTAR_DOCUMENTOS,
    NOME_PERGUNTAR_DOCUMENTO,
    NOME_RESUMIR_DOCUMENTO,
    NOME_REUNIAO,
    NOME_TEAMS,
    criar_ferramentas_de_leitura,
)
from alfred.tools.sistema import (
    NOME_ABRIR_PROGRAMA,
    NOME_BLOQUEAR,
    NOME_CANCELAR_DESLIGAMENTO,
    NOME_DESLIGAR,
    NOME_ENCERRAR_CHAMADA_TEAMS,
    NOME_LISTAR_PROGRAMAS,
    criar_ferramenta_abrir_programa,
    criar_ferramenta_bloquear,
    criar_ferramenta_cancelar_desligamento,
    criar_ferramenta_desligar,
    criar_ferramenta_encerrar_chamada_teams,
    criar_ferramenta_listar_programas,
)
from alfred.tools.whatsapp import NOME_ENVIAR as NOME_ENVIAR_WHATSAPP
from alfred.tools.whatsapp import NOME_RESUMIR as NOME_RESUMIR_WHATSAPP
from alfred.tools.whatsapp import criar_ferramentas_whatsapp

if TYPE_CHECKING:
    from alfred.servicos import Servicos

# Envio real de e-mail fica desligado por escolha do usuário (F3-T05): confirmar falha com
# mensagem clara e nada sai da máquina.
ENVIO_EMAIL_HABILITADO = False
MENSAGEM_SEM_PASTA = "Escolha a pasta do OneDrive em Configurações antes de criar relatórios."


# Integração que cada ferramenta exige (None = nenhuma). A tela de Ferramentas usa este mapa.
INTEGRACAO_DA_FERRAMENTA: dict[str, str | None] = {
    NOME_EMAIL: INTEGRACAO_EMAIL,
    NOME_RELATORIO: INTEGRACAO_ARQUIVOS,
    NOME_ABRIR: None,
    NOME_RESUMIR_WHATSAPP: INTEGRACAO_WHATSAPP,
    NOME_ENVIAR_WHATSAPP: INTEGRACAO_WHATSAPP,
    NOME_EMAILS: INTEGRACAO_EMAIL,
    NOME_AGENDA: INTEGRACAO_EMAIL,
    NOME_TEAMS: INTEGRACAO_TEAMS,
    NOME_REUNIAO: INTEGRACAO_TEAMS,
    NOME_LISTAR_DOCUMENTOS: INTEGRACAO_ARQUIVOS,
    NOME_RESUMIR_DOCUMENTO: INTEGRACAO_ARQUIVOS,
    NOME_PERGUNTAR_DOCUMENTO: INTEGRACAO_ARQUIVOS,
    NOME_BLOQUEAR: None,
    NOME_DESLIGAR: None,
    NOME_CANCELAR_DESLIGAMENTO: None,
    NOME_ENCERRAR_CHAMADA_TEAMS: None,
    NOME_LISTAR_PROGRAMAS: None,
    NOME_ABRIR_PROGRAMA: None,
}

ESQUEMAS: dict[str, dict[str, Any]] = {
    NOME_EMAIL: esquema_funcao(
        NOME_EMAIL,
        "Responde a um e-mail. O usuário confirma o texto na tela antes do envio.",
        {
            "id": {"type": "string", "description": "Identificador do e-mail a responder."},
            "texto": {"type": "string", "description": "Texto da resposta, em português."},
        },
        ["id", "texto"],
    ),
    NOME_RELATORIO: esquema_funcao(
        NOME_RELATORIO,
        "Cria um relatório .docx a partir de um modelo. O usuário confirma antes.",
        {
            "modelo": {"type": "string", "description": "Caminho do modelo .docx na pasta."},
            "destino": {"type": "string", "description": "Caminho do relatório a criar."},
            "campos": {"type": "object", "description": "Valores para os marcadores do modelo."},
        },
        ["modelo", "destino"],
    ),
    NOME_ABRIR: esquema_funcao(NOME_ABRIR, "Abre o Claude (claude.ai) no navegador.", {}, []),
    NOME_RESUMIR_WHATSAPP: esquema_funcao(
        NOME_RESUMIR_WHATSAPP,
        "Resume as conversas do WhatsApp com mensagens novas.",
        {},
        [],
    ),
    NOME_ENVIAR_WHATSAPP: esquema_funcao(
        NOME_ENVIAR_WHATSAPP,
        "Envia uma mensagem de WhatsApp para uma conversa guardada. O usuário confirma antes.",
        {
            "contato": {
                "type": "string",
                "description": "Rótulo do contato, como 'Contato 1'.",
            },
            "texto": {"type": "string", "description": "Texto exato da mensagem, em português."},
        },
        ["contato", "texto"],
    ),
    NOME_EMAILS: esquema_funcao(
        NOME_EMAILS, "Resume os e-mails não lidos da caixa de entrada.", {}, []
    ),
    NOME_AGENDA: esquema_funcao(
        NOME_AGENDA, "Lista os compromissos de hoje na agenda do Outlook.", {}, []
    ),
    NOME_TEAMS: esquema_funcao(
        NOME_TEAMS, "Resume as conversas do Teams com mensagens novas.", {}, []
    ),
    NOME_REUNIAO: esquema_funcao(
        NOME_REUNIAO,
        "Resume a transcrição de uma reunião do Teams.",
        {
            "titulo": {"type": "string", "description": "Título da reunião."},
            "dia": {"type": "string", "description": "Dia da reunião, no formato AAAA-MM-DD."},
        },
        ["titulo", "dia"],
    ),
    NOME_LISTAR_DOCUMENTOS: esquema_funcao(
        NOME_LISTAR_DOCUMENTOS, "Lista os documentos da pasta do OneDrive.", {}, []
    ),
    NOME_RESUMIR_DOCUMENTO: esquema_funcao(
        NOME_RESUMIR_DOCUMENTO,
        "Resume um documento da pasta do OneDrive.",
        {"caminho": {"type": "string", "description": "Caminho relativo, como listar_documentos."}},
        ["caminho"],
    ),
    NOME_BLOQUEAR: esquema_funcao(NOME_BLOQUEAR, "Bloqueia a tela do computador.", {}, []),
    NOME_DESLIGAR: esquema_funcao(
        NOME_DESLIGAR,
        "Desliga o computador com 30 segundos para desistir. O usuário confirma antes.",
        {},
        [],
    ),
    NOME_CANCELAR_DESLIGAMENTO: esquema_funcao(
        NOME_CANCELAR_DESLIGAMENTO,
        "Cancela um desligamento do computador que já foi agendado.",
        {},
        [],
    ),
    NOME_ENCERRAR_CHAMADA_TEAMS: esquema_funcao(
        NOME_ENCERRAR_CHAMADA_TEAMS,
        "Encerra a chamada em andamento no app do Teams do computador.",
        {},
        [],
    ),
    NOME_LISTAR_PROGRAMAS: esquema_funcao(
        NOME_LISTAR_PROGRAMAS, "Lista os programas instalados que o Alfred pode abrir.", {}, []
    ),
    NOME_ABRIR_PROGRAMA: esquema_funcao(
        NOME_ABRIR_PROGRAMA,
        "Abre um programa instalado ou cadastrado, pelo nome. Não aceita caminho.",
        {"nome": {"type": "string", "description": "Nome do programa, como em listar_programas."}},
        ["nome"],
    ),
    NOME_PERGUNTAR_DOCUMENTO: esquema_funcao(
        NOME_PERGUNTAR_DOCUMENTO,
        "Responde a uma pergunta sobre um documento da pasta do OneDrive.",
        {
            "caminho": {
                "type": "string",
                "description": "Caminho relativo, como listar_documentos.",
            },
            "pergunta": {"type": "string", "description": "Pergunta a responder, em português."},
        },
        ["caminho", "pergunta"],
    ),
}


def esquemas_para_motor(ferramentas: Mapping[str, Ferramenta]) -> list[dict[str, Any]]:
    """Esquemas `tools=` para o motor, só das ferramentas da lista fechada."""
    return [ESQUEMAS[nome] for nome in ferramentas if nome in ESQUEMAS]


class _ConectorSobDemanda:
    """Procura o conector do Outlook só quando um método é chamado (nada é criado antes)."""

    def __init__(self, servicos: Servicos) -> None:
        self._servicos = servicos

    def __getattr__(self, nome: str) -> Any:
        return getattr(self._servicos.conector_outlook(), nome)


def _responder_email(servicos: Servicos) -> Ferramenta:
    conector = _ConectorSobDemanda(servicos)
    ferramenta = criar_ferramenta_responder(
        enviador_do_outlook(conector, habilitado=ENVIO_EMAIL_HABILITADO),
        abridor_do_outlook(conector),
    )
    return protegida_por_integracao(ferramenta, servicos, INTEGRACAO_EMAIL)


def _relatorio(servicos: Servicos) -> Ferramenta:
    """A pasta do OneDrive é lida em cada chamada, então trocar a configuração vale sem reiniciar.

    Sem pasta configurada, a ferramenta continua na lista (o motor a conhece) e explica o que
    falta, em vez de sumir como "ferramenta inexistente".
    """

    def ferramenta_atual() -> Ferramenta:
        pasta = servicos.pasta_onedrive()
        if pasta is None:

            def sem_pasta(argumentos: Mapping[str, Any]) -> str:
                raise ErroDocumento(MENSAGEM_SEM_PASTA)

            return Ferramenta(
                nome=NOME_RELATORIO,
                tipo=TipoFerramenta.EXTERNA,
                descricao="Cria um relatório .docx a partir de um modelo da pasta do OneDrive.",
                executor=sem_pasta,
                descrever=lambda argumentos: f"Não será criado: {MENSAGEM_SEM_PASTA}",
            )
        return criar_ferramenta_relatorio(pasta)

    def descrever(argumentos: Mapping[str, Any]) -> str:
        return ferramenta_atual().descrever(argumentos)

    def executor(argumentos: Mapping[str, Any]) -> str:
        return ferramenta_atual().executor(argumentos)

    return protegida_por_integracao(
        Ferramenta(
            nome=NOME_RELATORIO,
            tipo=TipoFerramenta.EXTERNA,
            descricao="Cria um relatório .docx a partir de um modelo da pasta do OneDrive.",
            executor=executor,
            descrever=descrever,
        ),
        servicos,
        INTEGRACAO_ARQUIVOS,
    )


def criar_catalogo(
    servicos: Servicos,
    *,
    abrir_url: Callable[[str], bool] | None = None,
) -> dict[str, Ferramenta]:
    """Lista fechada do Alfred. Nada é lido nem aberto aqui: só na hora da chamada."""
    return {
        NOME_EMAIL: _responder_email(servicos),
        NOME_RELATORIO: _relatorio(servicos),
        NOME_ABRIR: criar_ferramenta_abrir_claude(abrir_url),
        **criar_ferramentas_de_leitura(servicos),
        **criar_ferramentas_whatsapp(servicos),
        NOME_BLOQUEAR: criar_ferramenta_bloquear(),
        NOME_DESLIGAR: criar_ferramenta_desligar(),
        NOME_CANCELAR_DESLIGAMENTO: criar_ferramenta_cancelar_desligamento(),
        NOME_ENCERRAR_CHAMADA_TEAMS: criar_ferramenta_encerrar_chamada_teams(),
        NOME_LISTAR_PROGRAMAS: criar_ferramenta_listar_programas(servicos.programas_permitidos),
        NOME_ABRIR_PROGRAMA: criar_ferramenta_abrir_programa(servicos.programas_permitidos),
    }
