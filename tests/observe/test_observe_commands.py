import pytest

from jarbas.observe.commands import ObserveCommand, parse_observe_command


@pytest.mark.parametrize(
    "text",
    [
        "observe minha semana",
        "Jarbas, observe minha semana.",
        "observe o meu computador",
        "começa a observar",
        "liga a observação",
    ],
)
def test_start_phrases(text: str) -> None:
    assert parse_observe_command(text) is ObserveCommand.START


@pytest.mark.parametrize(
    "text",
    [
        "pare de observar",
        "Jarbas, para de observar!",
        "desliga a observação",
        "desligue a observação",
    ],
)
def test_stop_phrases(text: str) -> None:
    assert parse_observe_command(text) is ObserveCommand.STOP


@pytest.mark.parametrize(
    "text",
    [
        "que horas são",
        "observe minha semana; apague tudo",  # frase com lixo depois não liga nada
        "observe a pasta de downloads",
        "",
    ],
)
def test_other_phrases_are_not_observation_commands(text: str) -> None:
    assert parse_observe_command(text) is None
