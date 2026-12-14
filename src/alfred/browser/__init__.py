"""Automação de navegador (Playwright) com perfil persistente do Alfred.

O perfil fica na pasta de dados do usuário e guarda as sessões do Outlook Web e do
Teams Web. Nada disso vai para o repositório, para log ou para o motor de IA.
"""

from alfred.browser.errors import ErroNavegador, LoginRequiredError, PageChangedError
from alfred.browser.profile import PerfilNavegador, garantir_sessao, url_de_login

__all__ = [
    "ErroNavegador",
    "garantir_sessao",
    "LoginRequiredError",
    "PageChangedError",
    "PerfilNavegador",
    "url_de_login",
]
