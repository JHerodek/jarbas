"""Seletores do Teams Web (teams.microsoft.com).

Preferem papel e rótulo acessível. Os atributos `data-chat-id` e `data-nao-lida` são
convenções deste projeto: confirmar a estrutura real no Windows antes de dar a tarefa
por pronta (passo manual no PR).
"""

HOST_TEAMS = "teams.microsoft.com"
URL_TEAMS = f"https://{HOST_TEAMS}"
URL_CHATS = f"{URL_TEAMS}/v2/"

LISTA_CHATS = "[role='listbox'][aria-label='Chats']"
ITEM_CHAT = f"{LISTA_CHATS} [role='option'][data-chat-id]"
CAMPO_NOME_CHAT = "[aria-label='Nome do chat']"
CAMPO_PREVIA_CHAT = "[aria-label='Prévia']"
CAMPO_HORA_CHAT = "[aria-label='Hora']"

LISTA_MENSAGENS = "[role='list'][aria-label='Mensagens']"
ITEM_MENSAGEM = f"{LISTA_MENSAGENS} [role='listitem']"
CAMPO_AUTOR = "[aria-label='Autor']"
CAMPO_HORA_MENSAGEM = "[aria-label='Hora']"
CAMPO_TEXTO_MENSAGEM = "[aria-label='Texto da mensagem']"
