"""AC015: apelidos e endereços http(s), tecla de mídia e fechamento das janelas do navegador."""

import pytest

from jarbas.tools.browser import BROWSER_PROCESSES, VK_MEDIA_PLAY_PAUSE, build_browser_tools
from jarbas.tools.registry import ToolError, ToolRegistry

ALIASES = {"youtube": "https://www.youtube.com", "outlook web": "https://outlook.office.com"}


class FakeWindows:
    """Backend de janelas simulado: só registra pedidos de fechamento normal."""

    def __init__(self, handles: list[int]) -> None:
        self.handles = handles
        self.closed: list[int] = []

    def find(self, process_names: frozenset[str]) -> list[int]:
        assert process_names == BROWSER_PROCESSES
        return list(self.handles)

    def request_close(self, handle: int) -> None:
        self.closed.append(handle)


def _registry(
    opened: list[str],
    keys: list[int] | None = None,
    windows: FakeWindows | None = None,
) -> ToolRegistry:
    return build_browser_tools(
        ToolRegistry(),
        ALIASES,
        opener=opened.append,
        media_key=(keys if keys is not None else []).append,
        windows=windows or FakeWindows([]),
    )


def test_apelido_abre_o_endereço_da_lista_sem_diferenciar_maiuscula() -> None:
    opened: list[str] = []
    registry = _registry(opened)

    assert registry.call("open_website", {"site": "YouTube"}) == "Abri www.youtube.com."
    assert registry.call("open_website", {"site": "Outlook Web"}) == "Abri outlook.office.com."
    assert opened == ["https://www.youtube.com", "https://outlook.office.com"]


def test_endereço_sem_esquema_ganha_https() -> None:
    opened: list[str] = []
    registry = _registry(opened)

    registry.call("open_website", {"site": "www.example.com/pagina"})

    assert opened == ["https://www.example.com/pagina"]


def test_endereço_http_e_https_sao_aceitos() -> None:
    opened: list[str] = []
    registry = _registry(opened)

    registry.call("open_website", {"site": "http://exemplo.com.br"})
    registry.call("open_website", {"site": "https://exemplo.com.br"})

    assert opened == ["http://exemplo.com.br", "https://exemplo.com.br"]


@pytest.mark.parametrize(
    "site",
    [
        "file:///C:/Users/x/segredo.txt",
        "javascript:alert(1)",
        "data:text/html,<script>x</script>",
        "ms-teams:/l/chat",
        "ftp://exemplo.com",
        "https://",
        "",
        "   ",
        "exemplo com espaço",
    ],
)
def test_recusa_esquemas_que_nao_sao_http_e_endereços_vazios(site: str) -> None:
    opened: list[str] = []
    registry = _registry(opened)

    with pytest.raises(ToolError):
        registry.call("open_website", {"site": site})
    assert opened == []


def test_play_pause_envia_a_tecla_de_midia() -> None:
    keys: list[int] = []
    registry = _registry([], keys=keys)

    assert registry.call("media_play_pause", {}) == "Play/pausa enviado."
    assert keys == [VK_MEDIA_PLAY_PAUSE]


def test_fechar_navegador_pede_fechamento_normal_de_cada_janela() -> None:
    windows = FakeWindows([101, 202])
    registry = _registry([], windows=windows)

    resposta = registry.call("close_browser", {})

    assert windows.closed == [101, 202]
    assert resposta == "Pedi para fechar 2 janela(s) do navegador."


def test_fechar_navegador_quando_ele_nao_esta_aberto() -> None:
    windows = FakeWindows([])
    registry = _registry([], windows=windows)

    assert registry.call("close_browser", {}) == "O navegador não está aberto."
    assert windows.closed == []


def test_lista_de_navegadores_nao_inclui_processos_de_sistema() -> None:
    assert "explorer.exe" not in BROWSER_PROCESSES
    assert all(name.endswith(".exe") for name in BROWSER_PROCESSES)
