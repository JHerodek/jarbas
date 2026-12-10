"""Ponto de entrada do Jarbas: `uv run jarbas` abre a janela; `--version` imprime a versão."""

import argparse
from collections.abc import Sequence

from jarbas import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jarbas",
        description="Assistente pessoal em pt-BR.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"jarbas {__version__}",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    parser.parse_args(argv)
    # Import tardio: a janela só carrega o Qt quando o app realmente abre.
    from jarbas.app import run

    return run()


if __name__ == "__main__":
    raise SystemExit(main())
