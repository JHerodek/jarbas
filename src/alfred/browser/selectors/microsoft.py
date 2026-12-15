"""Endereços e seletores comuns à Microsoft 365 (login e páginas de entrada)."""

HOSTS_LOGIN_MICROSOFT: tuple[str, ...] = (
    "login.microsoftonline.com",
    "login.microsoft.com",
    "login.live.com",
    "account.live.com",
)

# Onde o usuário cai depois de entrar. A Microsoft mudou os endereços para `*.cloud.microsoft`: a
# página abre em `outlook.cloud.microsoft` e só então a própria página manda para o login.
HOSTS_APP_MICROSOFT: tuple[str, ...] = (
    "outlook.office.com",
    "outlook.office365.com",
    "outlook.cloud.microsoft",
    "m365.cloud.microsoft",
    "office.com",
    "www.office.com",
    "teams.microsoft.com",
    "teams.cloud.microsoft",
)
