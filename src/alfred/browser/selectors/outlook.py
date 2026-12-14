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

URL_CALENDARIO = f"{URL_OUTLOOK}/calendar/view/week"
GRADE_AGENDA = "[role='grid'][aria-label='Agenda']"
AGENDA_ITENS = f"{GRADE_AGENDA} [role='option']"
CAMPO_TITULO = "[aria-label='Título']"
BOTAO_PROXIMA_SEMANA = "[role='button'][aria-label='Próxima semana']"
CAMPO_HORARIO = "[aria-label='Horário']"
CAMPO_LOCAL = "[aria-label='Local']"
CAMPO_ORGANIZADOR = "[aria-label='Organizador']"
CORPO_RESPOSTA = "[aria-label='Corpo da resposta']"
