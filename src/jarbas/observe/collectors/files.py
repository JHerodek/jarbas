"""Coletor de arquivos e pastas (fonte `arquivos`): criação, movimentação e abertura.

Só observa as pastas que o usuário escolheu, e só dentro das pastas permitidas da configuração.
O watchdog roda em outra thread e apenas enfileira o que viu. Quem grava é `drain`, chamado na
thread da interface, porque a conexão SQLite só pode ser usada na thread que a criou.

Detalhe guardado: operação, nome da pasta observada e extensão. Nunca o caminho completo nem o
nome do arquivo (ver specs/features/observe/spec.md, seção Segurança e privacidade).
"""

import queue
from pathlib import Path
from typing import Any

from watchdog.events import (
    FileCreatedEvent,
    FileMovedEvent,
    FileOpenedEvent,
    FileSystemEvent,
    FileSystemEventHandler,
)
from watchdog.observers import Observer
from watchdog.observers.api import BaseObserver

from jarbas.observe.session import ObservationSession

SOURCE = "arquivos"
_OPERATIONS: dict[type[FileSystemEvent], str] = {
    FileCreatedEvent: "criado",
    FileMovedEvent: "movido",
    FileOpenedEvent: "aberto",
}


class FolderOutsideAllowedError(ValueError):
    """Pasta escolhida fora das pastas permitidas da configuração."""


class _FolderHandler(FileSystemEventHandler):
    def __init__(self, folder: Path, pending: "queue.SimpleQueue[tuple[str, Path, str]]") -> None:
        super().__init__()
        self._folder = folder
        self._pending = pending

    def dispatch(self, event: FileSystemEvent) -> None:
        operation = _OPERATIONS.get(type(event))
        if operation is None or event.is_directory:
            return
        target = event.dest_path if isinstance(event, FileMovedEvent) else event.src_path
        suffix = Path(str(target)).suffix.lower()
        self._pending.put((operation, self._folder, suffix))


class FilesCollector:
    def __init__(
        self,
        session: ObservationSession,
        folders: list[Path],
        allowed_folders: list[Path],
    ) -> None:
        resolved_allowed = [p.resolve() for p in allowed_folders]
        self._folders: list[Path] = []
        for folder in folders:
            resolved = folder.resolve()
            if not any(resolved.is_relative_to(allowed) for allowed in resolved_allowed):
                raise FolderOutsideAllowedError(f"pasta fora das permitidas: {folder.name}")
            self._folders.append(resolved)
        self._session = session
        self._pending: queue.SimpleQueue[tuple[str, Path, str]] = queue.SimpleQueue()
        self._observer: BaseObserver | None = None

    @property
    def folders(self) -> list[Path]:
        return list(self._folders)

    def start_watching(self) -> None:
        """Começa a observar as pastas escolhidas (uma thread do watchdog)."""
        if self._observer is not None:
            return
        observer = Observer()
        for folder in self._folders:
            observer.schedule(_FolderHandler(folder, self._pending), str(folder), recursive=True)
        observer.start()
        self._observer = observer

    def stop_watching(self) -> None:
        if self._observer is None:
            return
        self._observer.stop()
        self._observer.join()
        self._observer = None

    def drain(self) -> int:
        """Grava na sessão o que foi visto desde a última vez. Devolve quantos eventos entraram."""
        recorded = 0
        while True:
            try:
                operation, folder, suffix = self._pending.get_nowait()
            except queue.Empty:
                return recorded
            detail: dict[str, Any] = {
                "operacao": operation,
                "pasta": folder.name,
                "extensao": suffix,
            }
            if self._session.record(SOURCE, "arquivo", detail):
                recorded += 1
