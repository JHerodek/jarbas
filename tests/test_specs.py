from pathlib import Path

import pytest

SPECS_DIR = Path(__file__).resolve().parents[1] / "specs"
REQUIRED_SPECS = ["constitution.md", "context.md", "glossary.md"]


@pytest.mark.parametrize("name", REQUIRED_SPECS)
def test_base_spec_exists_and_is_not_empty(name: str) -> None:
    path = SPECS_DIR / name

    assert path.is_file(), f"falta {path}"
    assert path.read_text(encoding="utf-8").strip(), f"{path} está vazio"
