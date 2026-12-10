"""Leva chamadas feitas fora da thread da interface para a própria thread da interface.

O painel e os widgets são objetos Qt. Uma ferramenta pode ser chamada por um motor em outra
thread (ou por `asyncio.to_thread`); nesse caso a chamada entra numa fila Qt, roda na thread
da interface, e o resultado volta a quem chamou. Chamada já feita na thread da interface roda
direto.
"""

import threading
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, Signal, Slot


class _Job:
    def __init__(self, fn: Callable[..., Any], args: tuple[Any, ...]) -> None:
        self.fn = fn
        self.args = args
        self.result: Any = None
        self.error: Exception | None = None
        self.done = threading.Event()


class UiDispatcher(QObject):
    """Criado na thread da interface. `call` roda `fn` lá e espera o resultado."""

    _requested = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self._ui_thread = threading.current_thread()
        self._requested.connect(self._execute)

    def call(self, fn: Callable[..., Any], *args: Any) -> Any:
        if threading.current_thread() is self._ui_thread:
            return fn(*args)
        job = _Job(fn, args)
        self._requested.emit(job)
        job.done.wait()
        if job.error is not None:
            raise job.error
        return job.result

    @Slot(object)
    def _execute(self, job: _Job) -> None:
        try:
            job.result = job.fn(*job.args)
        except Exception as exc:
            job.error = exc
        finally:
            job.done.set()
