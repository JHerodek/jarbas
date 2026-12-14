"""Ferramentas do WhatsApp no chat (F7-T04): resumo (leitura) e envio confirmado (externa).

O envio só acontece pelo portão de confirmação (executor roda depois do "sim" na tela), e o
destino tem de ser uma conversa já guardada no banco: o motor não escolhe número.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from typing import Any

from alfred.automations.whatsapp_summary import conversas_com_novidades, resumir_conversa
from alfred.tools.comum import INTEGRACAO_WHATSAPP, protegida_por_integracao
from alfred.tools.registry import Ferramenta, TipoFerramenta
from alfred.tools.resumos import MODELO_RESUMO, MotorSobDemanda, dados_para_motor

NOME_RESUMIR = "resumir_whatsapp"
NOME_ENVIAR = "enviar_whatsapp"
TEXTO_MAXIMO = 2_000
MENSAGEM_SEM_NOVIDADES = "Nenhuma conversa do WhatsApp tem mensagens novas."
MENSAGEM_SEM_CONEXAO = (
    "O WhatsApp não está conectado. Ligue a integração e pareie em Configurações."
)
MENSAGEM_NAO_GUARDADA = "Essa conversa não está guardada no Alfred. Nada foi enviado."
MENSAGEM_NAO_CONFIRMADO = "O WhatsApp não confirmou o envio."


class ErroWhatsapp(Exception):
    """Pedido de WhatsApp que não pode ser atendido; a mensagem já está em pt-BR."""


def _nome_guardado(conexao: sqlite3.Connection, conversa_id: str) -> str | None:
    """Nome da conversa como está no banco, ou None se ela nunca foi guardada."""
    linha = conexao.execute(
        "SELECT remetente FROM mensagens_whatsapp WHERE conversa_id = ? ORDER BY id DESC LIMIT 1",
        (conversa_id,),
    ).fetchone()
    return str(linha[0]) if linha is not None else None


def _validar_envio(argumentos: Mapping[str, Any]) -> tuple[str, str]:
    conversa = argumentos.get("conversa")
    texto = argumentos.get("texto")
    if not isinstance(conversa, str) or not conversa.strip():
        raise ErroWhatsapp("Informe a conversa de destino.")
    if not isinstance(texto, str) or not texto.strip():
        raise ErroWhatsapp("A mensagem está vazia.")
    if len(texto.strip()) > TEXTO_MAXIMO:
        raise ErroWhatsapp(f"A mensagem passa de {TEXTO_MAXIMO} caracteres.")
    return conversa.strip(), texto.strip()


def _resumir(servicos: Any, motor: MotorSobDemanda) -> Ferramenta:
    def executor(argumentos: Mapping[str, Any]) -> str:
        conexao = servicos.abrir_conexao()
        try:
            conversas = conversas_com_novidades(conexao)
            if not conversas:
                return MENSAGEM_SEM_NOVIDADES
            partes = [
                resumir_conversa(
                    conexao,
                    conversa,
                    _nome_guardado(conexao, conversa) or conversa,
                    motor=motor,
                    modelo=MODELO_RESUMO,
                )
                for conversa in conversas
            ]
        finally:
            conexao.close()
        return dados_para_motor("\n\n".join(partes))

    ferramenta = Ferramenta(
        nome=NOME_RESUMIR,
        tipo=TipoFerramenta.LEITURA,
        descricao="Resume as conversas do WhatsApp com mensagens novas.",
        executor=executor,
        descrever=lambda argumentos: "Resume as conversas do WhatsApp com mensagens novas.",
    )
    return protegida_por_integracao(ferramenta, servicos, INTEGRACAO_WHATSAPP)


def _enviar(servicos: Any) -> Ferramenta:
    def destinatario(conversa: str) -> str:
        conexao = servicos.abrir_conexao()
        try:
            nome = _nome_guardado(conexao, conversa)
        finally:
            conexao.close()
        if nome is None:
            raise ErroWhatsapp(MENSAGEM_NAO_GUARDADA)
        return nome

    def descrever(argumentos: Mapping[str, Any]) -> str:
        try:
            conversa, texto = _validar_envio(argumentos)
            nome = destinatario(conversa)
        except ErroWhatsapp as erro:
            return f"Não será enviado: {erro}"
        return f'Enviar WhatsApp para {nome}: "{texto}"'

    def executor(argumentos: Mapping[str, Any]) -> str:
        conversa, texto = _validar_envio(argumentos)
        destinatario(conversa)  # confere de novo no momento do envio
        canal = servicos.canal_whatsapp_ativo()
        if canal is None:
            raise ErroWhatsapp(MENSAGEM_SEM_CONEXAO)
        if not canal.enviar_confirmado(conversa, texto):
            raise ErroWhatsapp(MENSAGEM_NAO_CONFIRMADO)
        return "Mensagem enviada pelo WhatsApp."

    ferramenta = Ferramenta(
        nome=NOME_ENVIAR,
        tipo=TipoFerramenta.EXTERNA,
        descricao="Envia uma mensagem de WhatsApp para uma conversa guardada.",
        executor=executor,
        descrever=descrever,
    )
    return protegida_por_integracao(ferramenta, servicos, INTEGRACAO_WHATSAPP)


def criar_ferramentas_whatsapp(servicos: Any) -> dict[str, Ferramenta]:
    """Ferramentas do WhatsApp. Nada é aberto nem enviado antes da chamada."""
    motor = MotorSobDemanda(servicos)
    return {NOME_RESUMIR: _resumir(servicos, motor), NOME_ENVIAR: _enviar(servicos)}
