import threading
import time
from collections.abc import Callable

from PySide6.QtCore import QCoreApplication

from jarbas.ui.dispatch import UiDispatcher


def _wait_while_running(worker: threading.Thread, limit: float = 5.0) -> None:
    """Processa eventos Qt enquanto a thread de trabalho roda: o teste faz o papel da interface."""
    end = time.monotonic() + limit
    while worker.is_alive() and time.monotonic() < end:
        QCoreApplication.processEvents()
        time.sleep(0.001)


def test_chamada_de_outra_thread_roda_na_thread_da_interface(qapp: object) -> None:
    dispatcher = UiDispatcher()
    rodou_em: list[str] = []

    def alterar() -> str:
        rodou_em.append(threading.current_thread().name)
        return "feito"

    resultado: list[object] = []

    def trabalho() -> None:
        resultado.append(dispatcher.call(alterar))

    worker = threading.Thread(target=trabalho, name="trabalho")
    worker.start()
    _wait_while_running(worker)
    worker.join(timeout=5)

    assert resultado == ["feito"]
    assert rodou_em == [threading.current_thread().name]


def test_erro_da_funcao_volta_a_quem_chamou(qapp: object) -> None:
    dispatcher = UiDispatcher()

    def falha() -> None:
        raise ValueError("falha de teste")

    erros: list[Exception] = []

    def trabalho() -> None:
        try:
            dispatcher.call(falha)
        except ValueError as exc:
            erros.append(exc)

    worker = threading.Thread(target=trabalho)
    worker.start()
    _wait_while_running(worker)
    worker.join(timeout=5)

    assert [str(e) for e in erros] == ["falha de teste"]


def test_chamada_na_thread_da_interface_roda_direto(qapp: object) -> None:
    dispatcher = UiDispatcher()
    chamada: Callable[[int], int] = lambda x: x * 2  # noqa: E731

    assert dispatcher.call(chamada, 21) == 42
