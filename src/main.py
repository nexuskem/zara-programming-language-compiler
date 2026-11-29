"""CLI entry point for the Zara compiler."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional

from src.week01_demo import run_demo


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="zara", description="Zara Compiler CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    week1_parser = subparsers.add_parser("week1", help="Run Week 1 symbol table demo")
    week1_parser.add_argument(
        "source",
        nargs="?",
        default="samples/valid/week01_symbols.zara",
        help="Path to a .zara source file",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "week1":
        run_demo(Path(args.source))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
