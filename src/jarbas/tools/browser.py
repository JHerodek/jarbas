"""Ferramentas do navegador: `open_website`, `media_play_pause` e `close_browser`.

Cada uma depende de um backend injetado (abridor, tecla de mídia, janelas do navegador padrão),
para que os testes rodem sem navegador. Os backends padrão usam a API do Windows e só
funcionam nele; fora do Windows, a chamada devolve `ToolError`.

`close_browser` nunca encerra processo: pede o fechamento normal de cada janela (WM_CLOSE,
como clicar no X). O navegador pode perguntar sobre abas; o Jarbas não responde por você.
"""

import importlib
import re
from collections.abc import Mapping
from typing import Any, Protocol
from urllib.parse import urlsplit

from jarbas.tools.desktop_open import Opener, fold_text, shell_open
from jarbas.tools.registry import ToolError, ToolRegistry

# Começo de esquema (`javascript:`, `file:`, `ms-teams:`), exceto porta (`localhost:3000`).
_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:(?!\d+(?:[/?#]|$))")
ALLOWED_SCHEMES = ("http", "https")
_BROWSER_PROCESSES = {
    "ChromeHTML": "chrome.exe",
    "MSEdgeHTM": "msedge.exe",
    "FirefoxURL": "firefox.exe",
    "BraveHTML": "brave.exe",
}


class MediaKey(Protocol):
    def __call__(self) -> None: ...


class BrowserWindows(Protocol):
    def windows_of_default_browser(self) -> list[int]: ...

    def request_close(self, handle: int) -> None: ...


def resolve_website(site: str, aliases: Mapping[str, str]) -> str:
    """Endereço para um apelido ou endereço digitado. Recusa esquema que não seja http."""
    text = site.strip()
    if not text:
        raise ToolError("endereço vazio")
    table = {fold_text(alias): url for alias, url in aliases.items()}
    if fold_text(text) in table:
        return table[fold_text(text)]

    if text.lower().startswith(("http://", "https://")):
        url = text
    elif _SCHEME_RE.match(text):
        raise ToolError("só endereços http e https podem ser abertos")
    else:
        url = "https://" + text
    if any(char.isspace() for char in url):
        raise ToolError("endereço inválido")
    parts = urlsplit(url)
    if parts.scheme not in ALLOWED_SCHEMES or not parts.hostname:
        raise ToolError("endereço inválido")
    return url


def build_browser_tools(
    registry: ToolRegistry,
    site_aliases: Mapping[str, str],
    *,
    opener: Opener = shell_open,
    media_key: MediaKey | None = None,
    browser: BrowserWindows | None = None,
) -> ToolRegistry:
    """Registra `open_website`, `media_play_pause` e `close_browser`."""
    aliases = dict(site_aliases)
    media = media_key if media_key is not None else _default_media_key
    windows = browser if browser is not None else _WindowsBrowser()

    def open_website(site: str) -> str:
        """Abre um apelido da lista ou um endereço http/https no navegador padrão."""
        url = resolve_website(site, aliases)
        host = urlsplit(url).hostname or ""
        opener(url)
        return f"abrindo {host}"

    def media_play_pause() -> str:
        """Aperta a tecla de play/pausa de mídia do Windows."""
        media()
        return "tecla de play/pausa enviada"

    def close_browser() -> str:
        """Fecha as janelas do navegador padrão pedindo o fechamento normal."""
        handles = windows.windows_of_default_browser()
        if not handles:
            return "o navegador não está aberto"
        for handle in handles:
            windows.request_close(handle)
        return (
            f"pedi o fechamento de {len(handles)} janela(s) do navegador; "
            "se ele perguntar sobre abas, responda você"
        )

    registry.add(
        open_website,
        "Abre um apelido de site ou um endereço http/https no navegador.",
        params={"site": "Apelido (ex.: youtube) ou endereço, ex.: https://www.gov.br"},
    )
    registry.add(media_play_pause, "Aperta a tecla de play/pausa de mídia do Windows.")
    registry.add(close_browser, "Fecha as janelas do navegador padrão, sem matar o processo.")
    return registry


# Backends do Windows: não testados neste sistema (ver checagem manual, F8-T11).

WM_CLOSE = 0x0010
VK_MEDIA_PLAY_PAUSE = 0xB3
KEYEVENTF_KEYUP = 0x0002
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


def _windll() -> Any:
    dll = getattr(importlib.import_module("ctypes"), "windll", None)
    if dll is None:
        raise ToolError("controle do navegador só funciona no Windows")
    return dll


def _default_media_key() -> None:
    user32 = _windll().user32
    user32.keybd_event(VK_MEDIA_PLAY_PAUSE, 0, 0, 0)
    user32.keybd_event(VK_MEDIA_PLAY_PAUSE, 0, KEYEVENTF_KEYUP, 0)


class _WindowsBrowser:
    def windows_of_default_browser(self) -> list[int]:
        """Janelas visíveis do navegador padrão, achadas pelo nome do processo."""
        ctypes = importlib.import_module("ctypes")
        dll = _windll()
        executable = _default_browser_executable()
        user32, kernel32 = dll.user32, dll.kernel32
        kernel32.OpenProcess.restype = ctypes.c_void_p
        found: list[int] = []

        def visit(hwnd: int, _lparam: int) -> bool:
            if user32.IsWindowVisible(hwnd):
                pid = ctypes.c_ulong()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if _process_name(ctypes, kernel32, pid.value).lower() == executable:
                    found.append(hwnd)
            return True

        callback_type = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        user32.EnumWindows(callback_type(visit), 0)
        return found

    def request_close(self, handle: int) -> None:
        _windll().user32.PostMessageW(handle, WM_CLOSE, 0, 0)


def _default_browser_executable() -> str:
    """Nome do executável do navegador padrão, lido só para leitura do registro do usuário."""
    winreg = importlib.import_module("winreg")
    key_path = r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            prog_id, _ = winreg.QueryValueEx(key, "ProgId")
    except OSError as exc:
        raise ToolError("não consegui achar o navegador padrão") from exc
    for prefix, executable in _BROWSER_PROCESSES.items():
        if str(prog_id).startswith(prefix):
            return executable
    raise ToolError("navegador padrão não reconhecido")


def _process_name(ctypes: Any, kernel32: Any, pid: int) -> str:
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ""
    try:
        buffer = ctypes.create_unicode_buffer(1024)
        size = ctypes.c_ulong(1024)
        if not kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            return ""
        return str(buffer.value).rsplit("\\", 1)[-1]
    finally:
        kernel32.CloseHandle(handle)
