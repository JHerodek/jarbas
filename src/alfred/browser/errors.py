"""Erros tipados da automação de navegador. Mensagens são em pt-BR, para o usuário."""


class ErroNavegador(Exception):
    """Falha ao usar o navegador do Alfred."""


class LoginRequiredError(ErroNavegador):
    """A sessão não existe ou expirou: o usuário precisa entrar de novo."""

    def __init__(self, mensagem: str = "Entre de novo na sua conta Microsoft 365.") -> None:
        super().__init__(mensagem)


class PageChangedError(ErroNavegador):
    """A página não tem mais a estrutura esperada pelos seletores."""

    def __init__(
        self, mensagem: str = "A página mudou e o Alfred não reconhece mais o conteúdo."
    ) -> None:
        super().__init__(mensagem)
