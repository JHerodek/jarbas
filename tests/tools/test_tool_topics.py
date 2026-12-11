"""F9-T06: ferramentas por assunto (spec offline-mode, AC007)."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from jarbas.config import Config
from jarbas.engines.base import ToolSpec
from jarbas.tools.topics import TOPIC_TOOLS, select_tools, topics_for


def _specs(*names: str) -> list[ToolSpec]:
    return [ToolSpec(name, "", {"type": "object", "properties": {}}) for name in names]


@pytest.mark.parametrize(
    ("text", "topics"),
    [
        ("Procure nos meus arquivos .md onde aparece a palavra reuniao", {"arquivos"}),
        ("abra o youtube", {"web"}),
        ("que horas são?", {"sistema"}),
        ("abre o relógio", {"widgets"}),
        ("mande um e-mail para a Maria", {"email"}),
        ("ligue para o João no Teams", {"teams"}),
        ("Digite olá e aperte enter", {"tela"}),
        ("me conte uma piada", set()),
    ],
)
def test_assuntos_por_palavra_chave(text: str, topics: set[str]) -> None:
    assert topics_for(text) == topics


def test_so_vao_as_ferramentas_do_assunto_e_as_sem_assunto() -> None:
    specs = _specs("search_text", "open_website", "get_time", "ferramenta_nova")
    names = [s.name for s in select_tools("procure o arquivo", specs)]
    assert names == ["search_text", "ferramenta_nova"]


def test_sem_assunto_vao_todas() -> None:
    specs = _specs("search_text", "open_website")
    assert select_tools("me conte uma piada", specs) == specs


def test_toda_ferramenta_registrada_tem_assunto(tmp_path: Path) -> None:
    from jarbas.app import build_registry
    from jarbas.tools.desktop import build_desktop_tools

    class _Marks:
        def get(self, key: str) -> None:
            return None

        def set(self, key: str, value: str) -> None:
            return None

    config = Config(allowed_folders=[str(tmp_path)], shell_enabled=True)
    registry = build_registry(config)
    build_desktop_tools(
        registry,
        [tmp_path],
        config.site_aliases,
        marks=_Marks(),
        clock=lambda: datetime.now(UTC),
        engine_name=lambda: "gemma",
    )
    mapped = set().union(*TOPIC_TOOLS.values())
    widget_and_scripts = {"open_widget", "close_widget", "close_all_widgets", "run_script"}
    assert {spec.name for spec in registry.specs()} <= mapped
    assert widget_and_scripts <= mapped
