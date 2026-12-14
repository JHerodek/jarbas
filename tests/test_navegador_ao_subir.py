"""A tela só abre sozinha quando a bandeja do Windows (start.ps1) não cuida disso."""

import pytest

from alfred import app


@pytest.fixture
def agendamentos(monkeypatch: pytest.MonkeyPatch) -> list[tuple[float, object, tuple[str, ...]]]:
    chamadas: list[tuple[float, object, tuple[str, ...]]] = []

    class _TimerFalso:
        def __init__(self, intervalo: float, funcao: object, args: tuple[str, ...]) -> None:
            chamadas.append((intervalo, funcao, args))

        def start(self) -> None:
            pass

    monkeypatch.setattr(app.threading, "Timer", _TimerFalso)
    return chamadas


def test_sem_navegador_quando_a_bandeja_cuida_disso(agendamentos: list) -> None:
    app.abrir_navegador_ao_subir({"ALFRED_SEM_NAVEGADOR": "1"})

    assert agendamentos == []


def test_abre_o_navegador_por_padrao(agendamentos: list) -> None:
    app.abrir_navegador_ao_subir({})

    assert len(agendamentos) == 1
    assert agendamentos[0][2] == ("http://127.0.0.1:8765/",)
