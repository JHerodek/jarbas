import pytest

from jarbas.config import DEFAULT_SITE_ALIASES
from jarbas.tools.browser import build_browser_tools, resolve_website
from jarbas.tools.registry import ToolError, ToolRegistry


class Abridor:
    def __init__(self) -> None:
        self.abertos: list[str] = []

    def __call__(self, alvo: str) -> None:
        self.abertos.append(alvo)


class Midia:
    def __init__(self) -> None:
        self.apertos = 0

    def __call__(self) -> None:
        self.apertos += 1


class NavegadorFalso:
    """Só lista janelas e pede o fechamento. Não tem método para matar processo."""

    def __init__(self, janelas: list[int]) -> None:
        self.janelas = janelas
        self.fechamentos: list[int] = []

    def windows_of_default_browser(self) -> list[int]:
        return list(self.janelas)

    def request_close(self, handle: int) -> None:
        self.fechamentos.append(handle)


def _registro(
    abridor: Abridor | None = None,
    midia: Midia | None = None,
    navegador: NavegadorFalso | None = None,
) -> tuple[ToolRegistry, Abridor, Midia, NavegadorFalso]:
    abridor = abridor or Abridor()
    midia = midia or Midia()
    navegador = navegador or NavegadorFalso([])
    registro = build_browser_tools(
        ToolRegistry(),
        DEFAULT_SITE_ALIASES,
        opener=abridor,
        media_key=midia,
        browser=navegador,
    )
    return registro, abridor, midia, navegador


def test_apelido_resolve_sem_diferenca_de_caixa_nem_acento() -> None:
    assert resolve_website("YouTube", DEFAULT_SITE_ALIASES) == "https://www.youtube.com"
    assert resolve_website("  Outlook Web ", DEFAULT_SITE_ALIASES) == (
        "https://outlook.office.com/mail"
    )
    assert resolve_website("TÉAMS WEB", {"teams web": "https://teams.microsoft.com"}) == (
        "https://teams.microsoft.com"
    )


def test_endereco_sem_esquema_ganha_https_e_http_e_mantido() -> None:
    assert resolve_website("exemplo.com.br/a", {}) == "https://exemplo.com.br/a"
    assert resolve_website("http://exemplo.com", {}) == "http://exemplo.com"
    assert resolve_website("localhost:3000", {}) == "https://localhost:3000"


@pytest.mark.parametrize(
    "endereco",
    [
        "file:///etc/passwd",
        "javascript:alert(1)",
        "data:text/html,<script>x</script>",
        "ms-teams://chat",
        "mailto:alguem@exemplo.com",
        "https://",
        "exemplo com espaco",
    ],
)
def test_recusa_esquemas_e_enderecos_invalidos(endereco: str) -> None:
    with pytest.raises(ToolError):
        resolve_website(endereco, {})


def test_open_website_usa_apelido_e_devolve_so_o_dominio() -> None:
    registro, abridor, _, _ = _registro()

    resultado = registro.call("open_website", {"site": "gmail"})
    assert abridor.abertos == ["https://mail.google.com"]
    assert resultado == "abrindo mail.google.com"


def test_open_website_recusa_esquema_perigoso_sem_abrir() -> None:
    registro, abridor, _, _ = _registro()

    with pytest.raises(ToolError):
        registro.call("open_website", {"site": "file:///etc/passwd"})
    assert abridor.abertos == []


def test_media_play_pause_envia_a_tecla_uma_vez() -> None:
    registro, _, midia, _ = _registro()

    registro.call("media_play_pause", {})
    assert midia.apertos == 1


def test_close_browser_pede_fechamento_de_cada_janela() -> None:
    navegador = NavegadorFalso([101, 202])
    registro, _, _, _ = _registro(navegador=navegador)

    resultado = registro.call("close_browser", {})
    assert navegador.fechamentos == [101, 202]
    assert "2 janela(s)" in resultado


def test_close_browser_sem_navegador_aberto_diz_isso() -> None:
    navegador = NavegadorFalso([])
    registro, _, _, _ = _registro(navegador=navegador)

    assert registro.call("close_browser", {}) == "o navegador não está aberto"
    assert navegador.fechamentos == []


def test_ferramentas_do_navegador_nao_pedem_confirmacao() -> None:
    registro, _, _, _ = _registro()

    # `call` recusa ferramentas que pedem confirmação; estas três rodam direto.
    registro.call("media_play_pause", {})
    registro.call("open_website", {"site": "google"})
    registro.call("close_browser", {})
