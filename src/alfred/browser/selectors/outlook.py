"""Seletores do Outlook Web (outlook.office.com).

Preferem papel e rótulo acessível. O atributo `data-lida` é uma convenção deste
projeto para o estado de leitura: confirmar a estrutura real no Windows antes de
dar a tarefa por pronta (passo manual no PR).
"""

HOST_OUTLOOK = "outlook.office.com"
URL_OUTLOOK = f"https://{HOST_OUTLOOK}"
URL_CAIXA_ENTRADA = f"{URL_OUTLOOK}/mail/inbox"

PASTAS_LINKS = "[role='tree'] a[role='treeitem']"
LISTA_MENSAGENS = "[role='listbox'][aria-label='Lista de mensagens']"
ITEM_MENSAGEM = f"{LISTA_MENSAGENS} [role='option']"
CAMPO_REMETENTE = "[aria-label='Remetente']"
CAMPO_ASSUNTO = "[aria-label='Assunto']"
CAMPO_DATA = "[aria-label='Data']"
CAMPO_PREVIA = "[aria-label='Prévia']"
CORPO_MENSAGEM = "[aria-label='Corpo da mensagem']"
