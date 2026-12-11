"""Navegador: abrir sites, play/pause pela tecla de mídia e fechar as janelas do navegador.

- `open_website`: apelido da lista (`site_aliases`) ou endereço `http`/`https`. Sem esquema,
  ganha `https://`. Qualquer outro esquema (`file:`, `javascript:`, `data:`, protocolo de app)
  é recusado.
- `media_play_pause`: envia a tecla de mídia global do Windows (sem focar janela).
- `close_browser`: pede o fechamento normal das janelas de uma lista fixa de navegadores
  (como clicar no X). Nunca encerra processo à força e não lê o registro do Windows.

Abridor, tecla de mídia e janelas são injetados: os testes usam backends simulados.
"""

import sys
import webbrowser
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Protocol
from urllib.parse import urlsplit

from jarbas.tools.registry import ToolError, ToolRegistry
from jarbas.tools.text import fold

Opener = Callable[[str], None]
MediaKeySender = Callable[[int], None]

# Tecla de mídia play/pause (VK_MEDIA_PLAY_PAUSE).
VK_MEDIA_PLAY_PAUSE = 0xB3
# Navegadores que `close_browser` fecha: lista fixa, sem ler a associação do Windows.
BROWSER_PROCESSES: frozenset[str] = frozenset(
    {"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe"}
)
ALLOWED_SCHEMES = frozenset({"http", "https"})


class BrowserWindows(Protocol):
    """Janelas visíveis de navegador e o pedido de fechamento normal de cada uma."""

    def find(self, process_names: frozenset[str]) -> list[int]:
        """Identificadores das janelas com título cujo processo está na lista."""
        ...

    def request_close(self, handle: int) -> None:
        """Pede o fechamento normal da janela (equivale a clicar no X)."""
        ...


def normalize_url(raw: str) -> str:
    """Devolve um endereço http(s) completo, ou levanta `ToolError` se não for permitido."""
    text = raw.strip()
    if not text or any(ch.isspace() for ch in text):
        raise ToolError("endereço inválido")
    try:
        parts = urlsplit(text)
    except ValueError as exc:
        raise ToolError("endereço inválido") from exc
    if parts.scheme and parts.scheme.lower() not in ALLOWED_SCHEMES:
        raise ToolError(f"esquema não permitido: {parts.scheme}; use http ou https")
    if not parts.scheme:
        text = f"https://{text}"
        parts = urlsplit(text)
    if not parts.hostname:
        raise ToolError("endereço inválido")
    return text


def _default_open(url: str) -> None:
    """Abre no navegador padrão do sistema (o Windows decide qual é)."""
    webbrowser.open(url)


def _no_windows_backend(_: frozenset[str]) -> list[int]:
    raise ToolError("fechar o navegador só funciona no Windows")


def build_browser_tools(
    registry: ToolRegistry,
    aliases: Mapping[str, str],
    *,
    opener: Opener = _default_open,
    media_key: MediaKeySender | None = None,
    windows: BrowserWindows | None = None,
) -> ToolRegistry:
    """Registra `open_website`, `media_play_pause` e `close_browser`."""
    folded_aliases = {fold(name): url for name, url in aliases.items()}
    send_key = media_key if media_key is not None else _default_media_key
    backend = windows if windows is not None else _DefaultBrowserWindows()

    def open_website(site: str) -> str:
        """Abre um apelido da lista (ex.: YouTube) ou um endereço http/https no navegador."""
        url = folded_aliases.get(fold(site.strip()))
        if url is None:
            url = normalize_url(site)
        opener(url)
        return f"Abri {urlsplit(url).hostname}."

    def media_play_pause() -> str:
        """Dá play ou pausa no que estiver tocando (tecla de mídia do Windows)."""
        send_key(VK_MEDIA_PLAY_PAUSE)
        return "Play/pausa enviado."

    def close_browser() -> str:
        """Fecha as janelas do navegador, pedindo o fechamento normal. Não mata processo."""
        handles = backend.find(BROWSER_PROCESSES)
        if not handles:
            return "O navegador não está aberto."
        for handle in handles:
            backend.request_close(handle)
        return f"Pedi para fechar {len(handles)} janela(s) do navegador."

    registry.add(open_website, "Abre um site pelo apelido (ex.: YouTube) ou por um endereço.")
    registry.add(media_play_pause, "Dá play ou pausa no vídeo ou música que está tocando.")
    registry.add(close_browser, "Fecha as janelas do navegador, pedindo o fechamento normal.")
    return registry


def _default_media_key(vk: int) -> None:
    if sys.platform != "win32":
        raise ToolError("a tecla de mídia só funciona no Windows")
    _send_key_windows(vk)


# Código que só existe no Windows: fora dele, o mypy e os testes não o alcançam.
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _KEYUP = 0x0002
    _WM_CLOSE = 0x0010
    _PROCESS_QUERY_LIMITED = 0x1000
    _ENUM_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _send_key_windows(vk: int) -> None:
        _user32.keybd_event(vk, 0, 0, 0)
        _user32.keybd_event(vk, 0, _KEYUP, 0)

    def _process_name(pid: int) -> str:
        handle = _kernel32.OpenProcess(_PROCESS_QUERY_LIMITED, False, pid)
        if not handle:
            return ""
        try:
            size = wintypes.DWORD(1024)
            buffer = ctypes.create_unicode_buffer(1024)
            if not _kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
                return ""
            return Path(buffer.value).name.lower()
        finally:
            _kernel32.CloseHandle(handle)

    class _DefaultBrowserWindows:
        """Janelas visíveis com título, de processos da lista, por EnumWindows (Windows)."""

        def find(self, process_names: frozenset[str]) -> list[int]:
            found: list[int] = []

            def visit(hwnd: int, _lparam: int) -> bool:
                if not _user32.IsWindowVisible(hwnd) or not _user32.GetWindowTextLengthW(hwnd):
                    return True
                pid = wintypes.DWORD()
                _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if _process_name(pid.value) in process_names:
                    found.append(hwnd)
                return True

            callback = _ENUM_PROC(visit)  # mantém a referência viva durante EnumWindows
            _user32.EnumWindows(callback, 0)
            return found

        def request_close(self, handle: int) -> None:
            _user32.PostMessageW(handle, _WM_CLOSE, 0, 0)

else:

    def _send_key_windows(vk: int) -> None:  # pragma: no cover - só alcançado no Windows
        raise ToolError("a tecla de mídia só funciona no Windows")

    class _DefaultBrowserWindows:
        """Fora do Windows não há janelas de navegador para fechar."""

        def find(self, process_names: frozenset[str]) -> list[int]:
            return _no_windows_backend(process_names)

        def request_close(self, handle: int) -> None:  # pragma: no cover - find() já recusa
            raise ToolError("fechar o navegador só funciona no Windows")
