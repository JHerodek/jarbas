"""Peças compartilhadas pelas ferramentas do Alfred: integrações, erros e esquema de função."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from alfred.tools.registry import Ferramenta

MENSAGEM_RESUMO_ADIADO = (
    "{nome}: não consegui resumir agora. Tento de novo da próxima vez, sem perder as mensagens."
)

if TYPE_CHECKING:
    from alfred.servicos import Servicos

INTEGRACAO_EMAIL = "outlook_web"
INTEGRACAO_TEAMS = "teams_web"
INTEGRACAO_ARQUIVOS = "onedrive_folder"
INTEGRACAO_WHATSAPP = "whatsapp_baileys"


class ErroIntegracaoDesligada(Exception):
    """A integração necessária está desligada na tela de configurações."""

    def __init__(self, nome: str) -> None:
        super().__init__(f"A integração {nome} está desligada. Ligue em Configurações.")


def protegida_por_integracao(
    ferramenta: Ferramenta, servicos: Servicos, integracao: str
) -> Ferramenta:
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


def esquema_funcao(
    nome: str, descricao: str, propriedades: dict[str, Any], obrigatorios: list[str]
) -> dict[str, Any]:
    """Esquema de função no formato OpenAI, o que os motores recebem em `tools=`."""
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
