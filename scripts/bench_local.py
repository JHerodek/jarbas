"""Mede os modelos da IA local (Foundry Local) com os mesmos pedidos (F9-T02, AC009).

Uso manual, no notebook de referência (nunca pelo pytest):

    uv run python scripts/bench_local.py --models qwen3-4b,phi-4-mini --csv bench.csv

Cada pedido faz uma rodada com `LocalEngine.probe`: o modelo escolhe a ferramenta, mas
nada é executado. O servidor precisa estar no ar (`foundry status`).
"""

import argparse
import asyncio
import csv
import sys
import tempfile
import tomllib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from jarbas.app import build_registry, load_persona
from jarbas.config import Config, ConfigError, validate_local_url
from jarbas.engines.base import EngineUnavailable
from jarbas.engines.local import LocalEngine, ProbeResult
from jarbas.tools.desktop import build_desktop_tools
from jarbas.tools.registry import ToolRegistry
from jarbas.tools.topics import fold

DEFAULT_PROMPTS = Path(__file__).resolve().parent / "bench_prompts.toml"


@dataclass(frozen=True)
class Prompt:
    text: str
    tool: str
    args: dict[str, Any]


@dataclass(frozen=True)
class Summary:
    model: str
    scored: int
    tool_hits: int
    tool_expected: int
    args_hits: int
    avg_seconds: float
    max_seconds: float
    avg_prompt_tokens: float


@dataclass
class ModelRun:
    model: str
    results: list[tuple[Prompt, ProbeResult]] = field(default_factory=list)
    error: str = ""


class _NoMarks:
    """Marcas de ferramentas desligadas: o script só mede a escolha, não grava nada."""

    def get(self, key: str) -> str | None:
        return None

    def set(self, key: str, value: str) -> None:
        return None


def load_prompts(path: Path) -> list[Prompt]:
    """Lê os itens `[[prompt]]` do TOML; item malformado levanta ValueError."""
    with path.open("rb") as handle:
        data = tomllib.load(handle)
    items = data.get("prompt")
    if not isinstance(items, list) or not items:
        raise ValueError(f"{path.name}: nenhum item [[prompt]]")
    prompts: list[Prompt] = []
    for number, item in enumerate(items, start=1):
        text, tool, args = item.get("text"), item.get("tool"), item.get("args", {})
        if not isinstance(text, str) or not isinstance(tool, str) or not isinstance(args, dict):
            raise ValueError(f"{path.name}: item {number} sem text/tool/args válidos")
        prompts.append(Prompt(text=text, tool=tool, args=args))
    return prompts


def score(prompt: Prompt, result: ProbeResult) -> tuple[bool, bool]:
    """(acerto de ferramenta, acerto de argumentos). Argumentos só valem com ferramenta esperada."""
    tool_ok = result.tool == prompt.tool
    if not prompt.tool:
        return tool_ok, False
    args_ok = tool_ok and all(
        key in result.args and fold(str(value)) in fold(str(result.args[key]))
        for key, value in prompt.args.items()
    )
    return tool_ok, args_ok


def summarize(run: ModelRun) -> Summary:
    """Resume uma rodada de um modelo em acertos e tempos."""
    tool_hits = sum(score(p, r)[0] for p, r in run.results)
    expected = [(p, r) for p, r in run.results if p.tool]
    args_hits = sum(score(p, r)[1] for p, r in expected)
    seconds = [r.seconds for _, r in run.results]
    prompt_tokens = [r.prompt_tokens for _, r in run.results]
    count = len(run.results)
    return Summary(
        model=run.model,
        scored=count,
        tool_hits=tool_hits,
        tool_expected=len(expected),
        args_hits=args_hits,
        avg_seconds=sum(seconds) / count if count else 0.0,
        max_seconds=max(seconds, default=0.0),
        avg_prompt_tokens=sum(prompt_tokens) / count if count else 0.0,
    )


def format_table(summaries: list[Summary]) -> str:
    """Tabela de texto com um modelo por linha."""
    header = (
        f"{'modelo':<20} {'ferramenta':>12} {'argumentos':>12} "
        f"{'tempo médio':>12} {'tempo máx.':>11} {'tokens prompt':>14}"
    )
    lines = [header, "-" * len(header)]
    for s in summaries:
        tool = f"{s.tool_hits}/{s.scored}"
        args = f"{s.args_hits}/{s.tool_expected}"
        lines.append(
            f"{s.model:<20} {tool:>12} {args:>12} "
            f"{s.avg_seconds:>10.1f} s {s.max_seconds:>9.1f} s {s.avg_prompt_tokens:>14.0f}"
        )
    return "\n".join(lines)


def write_csv(path: Path, runs: list[ModelRun]) -> None:
    """Uma linha por pedido e modelo."""
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "modelo",
                "pedido",
                "ferramenta_esperada",
                "ferramenta_recebida",
                "acerto_ferramenta",
                "acerto_argumentos",
                "segundos",
                "tokens_prompt",
                "tokens_resposta",
            ]
        )
        for run in runs:
            for prompt, result in run.results:
                tool_ok, args_ok = score(prompt, result)
                writer.writerow(
                    [
                        run.model,
                        prompt.text,
                        prompt.tool,
                        result.tool,
                        int(tool_ok),
                        int(args_ok),
                        f"{result.seconds:.2f}",
                        result.prompt_tokens,
                        result.completion_tokens,
                    ]
                )


def build_bench_registry(folder: Path) -> ToolRegistry:
    """Registro como o do app, com a pasta temporária como única pasta permitida."""
    config = Config(allowed_folders=[str(folder)], shell_enabled=True)
    registry = build_registry(config)
    build_desktop_tools(
        registry,
        [folder],
        config.site_aliases,
        marks=_NoMarks(),
        clock=lambda: datetime.now(UTC),
        engine_name=lambda: "gemma",
    )
    return registry


async def run_model(
    model: str, prompts: list[Prompt], registry: ToolRegistry, url: str
) -> ModelRun:
    run = ModelRun(model=model)
    engine = LocalEngine(load_persona(), registry, model=model, url=url)
    try:
        for prompt in prompts:
            result = await engine.probe(prompt.text)
            run.results.append((prompt, result))
    except EngineUnavailable as exc:
        run.error = str(exc)
    return run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mede os modelos da IA local.")
    parser.add_argument("--models", required=True, help="ex.: qwen3-4b,phi-4-mini")
    parser.add_argument("--prompts", type=Path, default=DEFAULT_PROMPTS)
    parser.add_argument("--csv", type=Path, help="grava uma linha por pedido")
    parser.add_argument("--url", default="", help="só localhost ou 127.0.0.1")
    args = parser.parse_args(argv)

    models = [name.strip() for name in args.models.split(",") if name.strip()]
    try:
        url = validate_local_url(args.url)
    except ConfigError as exc:
        print(exc, file=sys.stderr)
        return 2
    prompts = load_prompts(args.prompts)

    with tempfile.TemporaryDirectory() as folder:
        registry = build_bench_registry(Path(folder))
        names = {spec.name for spec in registry.specs()}
        skipped = [p for p in prompts if p.tool and p.tool not in names]
        usable = [p for p in prompts if p not in skipped]

        runs: list[ModelRun] = []
        for model in models:
            print(f"Medindo {model} ({len(usable)} pedidos)...", file=sys.stderr)
            runs.append(asyncio.run(run_model(model, usable, registry, url)))

    summaries = [summarize(run) for run in runs if run.results]
    if summaries:
        print(format_table(summaries))
    for run in runs:
        if run.error:
            print(f"{run.model}: {run.error}", file=sys.stderr)
    if skipped:
        print("\nPedidos pulados (ferramenta fora do registro):")
        for prompt in skipped:
            print(f"  - {prompt.text} ({prompt.tool})")
    if args.csv:
        write_csv(args.csv, runs)
        print(f"CSV gravado em {args.csv}")
    return 0 if all(not run.error for run in runs) else 1


if __name__ == "__main__":
    raise SystemExit(main())
