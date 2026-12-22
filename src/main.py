"""CLI entry point for the Zara compiler."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional

from src.week01_demo import run_demo as run_week1_demo
from src.week02_demo import run_demo as run_week2_demo
from src.week03_demo import run_demo as run_week3_demo
from src.week04_demo import run_demo as run_week4_demo
from src.week05_demo import run_demo as run_week5_demo
from src.week06_demo import run_demo as run_week6_demo
from src.week07_demo import run_demo as run_week7_demo
from src.week08_demo import run_demo as run_week8_demo
from src.week09_demo import run_demo as run_week9_demo
from src.week10_demo import run_demo as run_week10_demo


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

    week2_parser = subparsers.add_parser("week2", help="Run Week 2 lexer demo")
    week2_parser.add_argument(
        "source",
        nargs="?",
        default="samples/valid/week02_lexer.zara",
        help="Path to a .zara source file",
    )

    week3_parser = subparsers.add_parser("week3", help="Run Week 3 top-down parser demo")
    week3_parser.add_argument(
        "source",
        nargs="?",
        default="samples/valid/week03_parser.zara",
        help="Path to a .zara source file",
    )
    week4_parser = subparsers.add_parser("week4", help="Run Week 4 bottom-up parser demo")
    week4_parser.add_argument(
        "source",
        nargs="?",
        default="samples/valid/week04_bottom_up.zara",
        help="Path to a .zara source file",
    )
    week4_parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional maximum number of trace rows to print",
    )
    week5_parser = subparsers.add_parser("week5", help="Run Week 5 semantic analysis demo")
    week5_parser.add_argument(
        "source",
        nargs="?",
        default="samples/valid/week05_semantics.zara",
        help="Path to a .zara source file",
    )
    week6_parser = subparsers.add_parser("week6", help="Run Week 6 syntax-directed translation demo")
    week6_parser.add_argument(
        "source",
        nargs="?",
        default="samples/valid/week06_sdt.zara",
        help="Path to a .zara source file",
    )
    week6_parser.add_argument(
        "--trace",
        dest="show_trace",
        action="store_true",
        default=True,
        help="Print step-by-step SDT attribute evaluation trace (default)",
    )
    week6_parser.add_argument(
        "--code-only",
        dest="show_trace",
        action="store_false",
        help="Print only the final intermediate instructions",
    )
    week7_parser = subparsers.add_parser("week7", help="Run Week 7 Three-Address Code (TAC) demo")
    week7_parser.add_argument(
        "source",
        nargs="?",
        default="samples/valid/week07_tac.zara",
        help="Path to a .zara source file",
    )
    week7_parser.add_argument(
        "--quads",
        action="store_true",
        default=False,
        help="Also print the indexed quadruple table",
    )
    week7_parser.add_argument(
        "--tac-only",
        dest="show_verification",
        action="store_false",
        default=True,
        help="Print only the TAC listing and summary",
    )
    week8_parser = subparsers.add_parser("week8", help="Run Week 8 TAC code optimization demo")
    week8_parser.add_argument(
        "source",
        nargs="?",
        default="samples/valid/week08_optimization.zara",
        help="Path to a .zara source file",
    )
    week8_parser.add_argument(
        "--blocks",
        action="store_true",
        default=False,
        help="Print basic blocks and detected natural loops before optimization",
    )
    week8_parser.add_argument(
        "--no-diff",
        dest="show_diff",
        action="store_false",
        default=True,
        help="Omit the unified before/after TAC diff",
    )
    week8_parser.add_argument(
        "--no-changes",
        dest="show_changes",
        action="store_false",
        default=True,
        help="Omit the itemized optimization change log",
    )
    week8_parser.add_argument(
        "--opt-only",
        action="store_true",
        default=False,
        help="Print only the optimized TAC listing and summary",
    )
    week9_parser = subparsers.add_parser("week9", help="Run Week 9 OOP support demo")
    week9_parser.add_argument(
        "source",
        nargs="?",
        default="samples/valid/week09_oop.zara",
        help="Path to a .zara source file",
    )
    week9_parser.add_argument(
        "--quads",
        action="store_true",
        default=False,
        help="Also print the indexed quadruple table",
    )
    week10_parser = subparsers.add_parser("week10", help="Run Week 10 machine code generation (ZaraASM) demo")
    week10_parser.add_argument(
        "source",
        nargs="?",
        default="samples/valid/week10_codegen.zara",
        help="Path to a .zara source file",
    )
    week10_parser.add_argument(
        "--optimize",
        action="store_true",
        default=False,
        help="Run Week 8 TAC optimizations before generating ZaraASM",
    )
    week10_parser.add_argument(
        "--layouts",
        action="store_true",
        default=False,
        help="Print class field/vtable layouts and subprogram stack frames",
    )
    week10_parser.add_argument(
        "--run",
        dest="execute",
        action="store_true",
        default=False,
        help="Execute the generated ZaraASM on the lightweight ZaraVM verifier",
    )
    week10_parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Optional output file path for the generated ZaraASM listing",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "week1":
        run_week1_demo(Path(args.source))
        return 0
    if args.command == "week2":
        return run_week2_demo(Path(args.source))
    if args.command == "week3":
        return run_week3_demo(Path(args.source))
    if args.command == "week4":
        return run_week4_demo(Path(args.source), max_trace_steps=args.limit)
    if args.command == "week5":
        return run_week5_demo(Path(args.source))
    if args.command == "week6":
        return run_week6_demo(Path(args.source), show_trace=args.show_trace)
    if args.command == "week7":
        return run_week7_demo(
            Path(args.source),
            show_quads=args.quads,
            show_verification=args.show_verification,
        )
    if args.command == "week8":
        if args.opt_only:
            return run_week8_demo(
                Path(args.source),
                show_blocks=False,
                show_changes=False,
                show_diff=False,
                show_verification=False,
            )
        return run_week8_demo(
            Path(args.source),
            show_blocks=args.blocks,
            show_changes=args.show_changes,
            show_diff=args.show_diff,
            show_verification=True,
        )
    if args.command == "week9":
        return run_week9_demo(Path(args.source), show_quads=args.quads)
    if args.command == "week10":
        return run_week10_demo(
            Path(args.source),
            optimize=args.optimize,
            show_layouts=args.layouts,
            execute=args.execute,
            output_path=args.out,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
