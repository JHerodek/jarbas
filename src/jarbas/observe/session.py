"""Sessão de observação: liga e desliga a coleta e é o único ponto de gravação dos coletores.

Regra da spec (specs/features/observe/spec.md): nenhum coletor grava com a sessão desligada.
Por isso todo evento passa por `ObservationSession.record`, que confere o estado e a fonte
antes de gravar. Coletores nunca falam com o banco diretamente.

A sessão começa sempre desligada: sessões que ficaram abertas com o app fechado são fechadas
na inicialização.
"""

import threading
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from jarbas.storage.observe_repository import ObserveRepository

SOURCES = ("historico", "apps", "arquivos", "navegador")
# Só o histórico do Jarbas liga sozinho; as outras fontes precisam de escolha explícita.
DEFAULT_SOURCES = frozenset({"historico"})

Clock = Callable[[], datetime]


class ObserveError(ValueError):
    """Pedido de observação inválido (fonte desconhecida)."""


def _utc_now() -> datetime:
    return datetime.now(UTC)


class ObservationSession:
    """Estado da observação. A gravação é protegida por trava: coletores podem rodar em threads."""

    def __init__(self, repository: ObserveRepository, clock: Clock = _utc_now) -> None:
        self._repo = repository
        self._clock = clock
        self._lock = threading.Lock()
        self._session_id: int | None = None
        self._started_at: datetime | None = None
        self._sources: frozenset[str] = frozenset()
        self._folders: tuple[Path, ...] = ()
        repository.close_open_sessions(clock().isoformat())

    @property
    def active(self) -> bool:
        return self._session_id is not None

    @property
    def sources(self) -> frozenset[str]:
        return self._sources

    @property
    def folders(self) -> tuple[Path, ...]:
        """Pastas de arquivos escolhidas para esta sessão (vazio se a fonte não foi ligada)."""
        return self._folders

    @property
    def started_at(self) -> datetime | None:
        return self._started_at

    def start(
        self,
        sources: frozenset[str] = DEFAULT_SOURCES,
        folders: tuple[Path, ...] = (),
    ) -> bool:
        """Liga a observação com as fontes e pastas pedidas. Devolve False se já estava ligada."""
        unknown = sources - set(SOURCES)
        if unknown:
            raise ObserveError(f"fonte desconhecida: {sorted(unknown)}")
        with self._lock:
            if self._session_id is not None:
                return False
            now = self._clock()
            self._session_id = self._repo.open_session(now.isoformat(), sorted(sources))
            self._started_at = now
            self._sources = frozenset(sources)
            self._folders = tuple(folders)
            return True

    def stop(self) -> bool:
        """Desliga a observação. Devolve False se já estava desligada."""
        with self._lock:
            if self._session_id is None:
                return False
            self._repo.close_session(self._session_id, self._clock().isoformat())
            self._session_id = None
            self._started_at = None
            self._sources = frozenset()
            self._folders = ()
            return True

    def record(
        self,
        source: str,
        kind: str,
        detail: dict[str, Any],
        duration_s: float | None = None,
    ) -> bool:
        """Grava um evento. Devolve False e não grava nada se a sessão estiver desligada
        ou se a fonte não estiver ligada nesta sessão."""
        with self._lock:
            if self._session_id is None or source not in self._sources:
                return False
            self._repo.add_event(
                self._session_id,
                source,
                kind,
                self._clock().isoformat(),
                duration_s,
                detail,
            )
            return True

    def clear_all(self) -> None:
        """Botão "apagar tudo": desliga a observação e apaga eventos, resumos e sessões."""
        with self._lock:
            if self._session_id is not None:
                self._repo.close_session(self._session_id, self._clock().isoformat())
            self._session_id = None
            self._started_at = None
            self._sources = frozenset()
            self._folders = ()
            self._repo.clear_all()

    def indicator(self) -> str:
        """Texto do indicador visível na tela, conforme o estado atual."""
        if self._started_at is None:
            return "Observação desligada"
        local = self._started_at.astimezone()
        return f"Observação ligada desde {local:%H:%M}"
