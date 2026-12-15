"""Ferramentas do WhatsApp no chat (F7-T04): resumo (leitura) e envio confirmado (externa).

O motor só vê rótulos ("Contato 1"), nunca número ou id. O envio só roda depois da confirmação
na tela, e o destino tem de ser um contato já guardado no banco. A prévia mostra para o usuário
o número (ou que é grupo), para ele conferir antes de confirmar.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from alfred.automations.whatsapp_summary import conversas_com_novidades, resumir_conversa
from alfred.connectors.whatsapp_store import conversa_pelo_rotulo, rotulo_da_conversa
from alfred.tools.comum import INTEGRACAO_WHATSAPP, MENSAGEM_RESUMO_ADIADO, protegida_por_integracao
from alfred.tools.registry import Ferramenta, TipoFerramenta
from alfred.tools.resumos import MODELO_RESUMO, MotorSobDemanda, dados_para_motor

NOME_RESUMIR = "resumir_whatsapp"
NOME_ENVIAR = "enviar_whatsapp"
TEXTO_MAXIMO = 2_000
MENSAGEM_SEM_NOVIDADES = "Nenhuma conversa do WhatsApp tem mensagens novas."
MENSAGEM_SEM_CONEXAO = (
    "O WhatsApp não está conectado. Ligue a integração e pareie em Configurações."
)
MENSAGEM_NAO_GUARDADO = "Esse contato não está guardado no Alfred. Nada foi enviado."
MENSAGEM_NAO_CONFIRMADO = "O WhatsApp não confirmou o envio."
_ROTULO = re.compile(r"Contato (\d+)")


class ErroWhatsapp(Exception):
    """Pedido de WhatsApp que não pode ser atendido; a mensagem já está em pt-BR."""


def _validar_envio(argumentos: Mapping[str, Any]) -> tuple[str, str]:
    contato = argumentos.get("contato")
    texto = argumentos.get("texto")
    if not isinstance(contato, str) or not contato.strip():
        raise ErroWhatsapp("Informe o contato de destino, como 'Contato 1'.")
    if not isinstance(texto, str) or not texto.strip():
        raise ErroWhatsapp("A mensagem está vazia.")
    if len(texto.strip()) > TEXTO_MAXIMO:
        raise ErroWhatsapp(f"A mensagem passa de {TEXTO_MAXIMO} caracteres.")
    return contato.strip(), texto.strip()


def _conversa_do_contato(conexao: Any, contato: str) -> str:
    """Id interno da conversa a partir do rótulo do motor; recusa rótulo que não existe."""
    casamento = _ROTULO.fullmatch(contato)
    conversa = conversa_pelo_rotulo(conexao, int(casamento.group(1))) if casamento else None
    if conversa is None:
        raise ErroWhatsapp(MENSAGEM_NAO_GUARDADO)
    return conversa


def _detalhe_para_o_usuario(conversa: str) -> str:
    """Só para a tela de confirmação: o usuário vê o destino real antes de confirmar."""
    if conversa.endswith("@g.us"):
        return "grupo do WhatsApp"
    numero = conversa.split("@", 1)[0]
    return f"número +{numero}" if numero.isdigit() else "número desconhecido"


def _resumir(servicos: Any, motor: MotorSobDemanda) -> Ferramenta:
    def executor(argumentos: Mapping[str, Any]) -> str:
        conexao = servicos.abrir_conexao()
        try:
            conversas = conversas_com_novidades(conexao)
            if not conversas:
                return MENSAGEM_SEM_NOVIDADES
            partes: list[str] = []
            falhas: list[Exception] = []
            for conversa in conversas:
                nome = f"Contato {rotulo_da_conversa(conexao, conversa)}"
                try:
                    partes.append(
                        resumir_conversa(conexao, conversa, nome, motor=motor, modelo=MODELO_RESUMO)
                    )
                except Exception as erro:
                    # O ponto de leitura só anda depois do motor: esta conversa fica para a próxima.
                    # Os resumos das outras, já feitos (e já marcados), não podem se perder.
                    falhas.append(erro)
                    partes.append(MENSAGEM_RESUMO_ADIADO.format(nome=nome))
            if len(falhas) == len(conversas):
                raise falhas[0]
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
    def descrever(argumentos: Mapping[str, Any]) -> str:
        try:
            contato, texto = _validar_envio(argumentos)
            conexao = servicos.abrir_conexao()
            try:
                conversa = _conversa_do_contato(conexao, contato)
            finally:
                conexao.close()
        except ErroWhatsapp as erro:
            return f"Não será enviado: {erro}"
        return f'Enviar para {contato} ({_detalhe_para_o_usuario(conversa)}): "{texto}"'

    def executor(argumentos: Mapping[str, Any]) -> str:
        contato, texto = _validar_envio(argumentos)
        conexao = servicos.abrir_conexao()
        try:
            conversa = _conversa_do_contato(conexao, contato)  # confere de novo, no envio
        finally:
            conexao.close()
        canal = servicos.canal_whatsapp_ativo()
        if canal is None:
            raise ErroWhatsapp(MENSAGEM_SEM_CONEXAO)
        if not canal.enviar_confirmado(conversa, texto):
            raise ErroWhatsapp(MENSAGEM_NAO_CONFIRMADO)
        return "Mensagem enviada pelo WhatsApp."

    ferramenta = Ferramenta(
        nome=NOME_ENVIAR,
        tipo=TipoFerramenta.EXTERNA,
        descricao="Envia uma mensagem de WhatsApp para um contato guardado.",
        executor=executor,
        descrever=descrever,
    )
    return protegida_por_integracao(ferramenta, servicos, INTEGRACAO_WHATSAPP)


def criar_ferramentas_whatsapp(servicos: Any) -> dict[str, Ferramenta]:
    """Ferramentas do WhatsApp. Nada é aberto nem enviado antes da chamada."""
    motor = MotorSobDemanda(servicos)
    return {NOME_RESUMIR: _resumir(servicos, motor), NOME_ENVIAR: _enviar(servicos)}
