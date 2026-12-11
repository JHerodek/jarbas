"""F9-T02: script de medição da IA local (spec offline-mode, AC009).

Sem servidor: o script é importado do arquivo e só as funções puras são testadas, com
resultados falsos.
"""

import csv
import importlib.util
from collections import Counter
from pathlib import Path
from types import ModuleType

import pytest

from jarbas.engines.local import ProbeResult
from jarbas.tools.topics import TOPIC_TOOLS

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("bench_local", SCRIPTS / "bench_local.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bench = _load()


def _result(tool: str = "", args: dict | None = None, seconds: float = 1.0, prompt: int = 100):
    return ProbeResult(
        tool=tool,
        args=args or {},
        seconds=seconds,
        prompt_tokens=prompt,
        completion_tokens=5,
    )


def test_prompts_do_arquivo_real_seguem_a_distribuicao() -> None:
    prompts = bench.load_prompts(SCRIPTS / "bench_prompts.toml")
    assert len(prompts) == 30
    tools = Counter(p.tool for p in prompts)
    assert tools["search_text"] + tools["find_files"] + tools["read_file"] + tools["list_dir"] == 10
    assert tools["get_time"] + tools["open_app"] == 6
    assert tools["open_website"] == 6
    assert tools["type_text"] + tools["press_keys"] == 4
    assert tools[""] == 4


def test_ferramentas_do_arquivo_real_existem_nos_assuntos() -> None:
    mapped = set().union(*TOPIC_TOOLS.values())
    for prompt in bench.load_prompts(SCRIPTS / "bench_prompts.toml"):
        assert not prompt.tool or prompt.tool in mapped, prompt.tool


def test_item_malformado_levanta_erro(tmp_path: Path) -> None:
    path = tmp_path / "p.toml"
    path.write_text('[[prompt]]\ntext = "oi"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="item 1"):
        bench.load_prompts(path)


def test_arquivo_sem_itens_levanta_erro(tmp_path: Path) -> None:
    path = tmp_path / "p.toml"
    path.write_text("x = 1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="nenhum item"):
        bench.load_prompts(path)


def test_acerto_de_ferramenta_e_de_argumentos() -> None:
    prompt = bench.Prompt("procure reunião", "search_text", {"query": "reuniao"})
    assert bench.score(prompt, _result("search_text", {"query": "Reunião"})) == (True, True)
    assert bench.score(prompt, _result("search_text", {"query": "contrato"})) == (True, False)
    assert bench.score(prompt, _result("find_files", {"query": "reuniao"})) == (False, False)


def test_conversa_sem_ferramenta_conta_so_a_escolha() -> None:
    prompt = bench.Prompt("me conte uma piada", "", {})
    assert bench.score(prompt, _result()) == (True, False)
    assert bench.score(prompt, _result("get_time")) == (False, False)


def test_resumo_e_tabela_com_resultados_falsos() -> None:
    search = bench.Prompt("procure reunião", "search_text", {"query": "reuniao"})
    talk = bench.Prompt("me conte uma piada", "", {})
    run = bench.ModelRun(
        model="qwen3-4b",
        results=[
            (search, _result("search_text", {"query": "reuniao"}, seconds=2.0, prompt=1000)),
            (talk, _result("get_time", seconds=4.0, prompt=200)),
        ],
    )

    summary = bench.summarize(run)

    assert summary.tool_hits == 1
    assert summary.scored == 2
    assert summary.args_hits == 1
    assert summary.tool_expected == 1
    assert summary.avg_seconds == 3.0
    assert summary.max_seconds == 4.0
    assert summary.avg_prompt_tokens == 600

    table = bench.format_table([summary])
    lines = table.splitlines()
    assert lines[0].startswith("modelo")
    assert "qwen3-4b" in lines[2]
    assert "1/2" in lines[2]
    assert "1/1" in lines[2]
    assert "3.0 s" in lines[2]


def test_modelo_sem_resultados_nao_quebra_o_resumo() -> None:
    summary = bench.summarize(bench.ModelRun(model="phi-4-mini"))
    assert (summary.scored, summary.avg_seconds, summary.max_seconds) == (0, 0.0, 0.0)


def test_csv_tem_uma_linha_por_pedido_e_modelo(tmp_path: Path) -> None:
    prompt = bench.Prompt("abra o youtube", "open_website", {"site": "youtube"})
    runs = [
        bench.ModelRun("qwen3-4b", [(prompt, _result("open_website", {"site": "youtube"}))]),
        bench.ModelRun("phi-4-mini", [(prompt, _result("get_time"))]),
    ]
    path = tmp_path / "bench.csv"

    bench.write_csv(path, runs)

    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    assert len(rows) == 3
    assert rows[1][:6] == ["qwen3-4b", "abra o youtube", "open_website", "open_website", "1", "1"]
    assert rows[2][4:6] == ["0", "0"]
