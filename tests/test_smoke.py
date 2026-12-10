import pytest

from jarbas import __version__
from jarbas.__main__ import main


def test_version_is_printed(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])

    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == f"jarbas {__version__}"


def test_no_arguments_opens_the_app(monkeypatch: pytest.MonkeyPatch) -> None:
    import jarbas.app

    monkeypatch.setattr(jarbas.app, "run", lambda: 7)

    assert main([]) == 7
