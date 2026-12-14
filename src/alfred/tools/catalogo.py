"""Lista fechada de ferramentas do Alfred, ligada às dependências reais (F7-T02).

Cada ferramenta de integração só roda com a integração ligada na tela: com ela desligada, a
ferramenta devolve "A integração X está desligada" sem tocar no navegador ou na pasta. Os
esquemas (`ESQUEMAS`) são o que o motor recebe em `tools=`, no formato de função da OpenAI.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import TYPE_CHECKING, Any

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

if TYPE_CHECKING:
    from alfred.servicos import Servicos

INTEGRACAO_EMAIL = "outlook_web"
INTEGRACAO_ARQUIVOS = "onedrive_folder"
# Envio real de e-mail fica desligado por escolha do usuário (F3-T05): confirmar falha com
# mensagem clara e nada sai da máquina.
ENVIO_EMAIL_HABILITADO = False
MENSAGEM_SEM_PASTA = "Escolha a pasta do OneDrive em Configurações antes de criar relatórios."


class ErroIntegracaoDesligada(Exception):
    """A integração necessária está desligada na tela de configurações."""

    def __init__(self, nome: str) -> None:
        super().__init__(f"A integração {nome} está desligada. Ligue em Configurações.")


def _esquema(
    nome: str, descricao: str, propriedades: dict[str, Any], obrigatorios: list[str]
) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": nome,
            "description": descricao,
            "parameters": {
                "type": "object",
                "properties": propriedades,
                "required": obrigatorios,
            },
        },
    }


ESQUEMAS: dict[str, dict[str, Any]] = {
    NOME_EMAIL: _esquema(
        NOME_EMAIL,
        "Responde a um e-mail. O usuário confirma o texto na tela antes do envio.",
        {
            "id": {"type": "string", "description": "Identificador do e-mail a responder."},
            "texto": {"type": "string", "description": "Texto da resposta, em português."},
        },
        ["id", "texto"],
    ),
    NOME_RELATORIO: _esquema(
        NOME_RELATORIO,
        "Cria um relatório .docx a partir de um modelo. O usuário confirma antes.",
        {
            "modelo": {"type": "string", "description": "Caminho do modelo .docx na pasta."},
            "destino": {"type": "string", "description": "Caminho do relatório a criar."},
            "campos": {"type": "object", "description": "Valores para os marcadores do modelo."},
        },
        ["modelo", "destino"],
    ),
    NOME_ABRIR: _esquema(NOME_ABRIR, "Abre o Claude (claude.ai) no navegador.", {}, []),
}


def esquemas_para_motor(ferramentas: Mapping[str, Ferramenta]) -> list[dict[str, Any]]:
    """Esquemas `tools=` para o motor, só das ferramentas da lista fechada."""
    return [ESQUEMAS[nome] for nome in ferramentas if nome in ESQUEMAS]


def _protegida(ferramenta: Ferramenta, servicos: Servicos, integracao: str) -> Ferramenta:
    """Ferramenta que só roda com a integração ligada, conferida na hora."""

    def descrever(argumentos: Mapping[str, Any]) -> str:
        if not servicos.integracao_ligada(integracao):
            return f"Não será feito: {ErroIntegracaoDesligada(integracao)}"
        return ferramenta.descrever(argumentos)

    def executor(argumentos: Mapping[str, Any]) -> str:
        if not servicos.integracao_ligada(integracao):
            raise ErroIntegracaoDesligada(integracao)
        return ferramenta.executor(argumentos)

    return replace(ferramenta, executor=executor, descrever=descrever)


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
    return _protegida(ferramenta, servicos, INTEGRACAO_EMAIL)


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

    return _protegida(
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
    }
