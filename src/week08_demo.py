"""Week 8 TAC code optimization demo runner."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional

from src.lexer import Lexer, format_errors as format_lex_errors
from src.optimizer import optimize_tac
from src.parser import Parser, format_errors as format_parse_errors
from src.semantic_analyzer import SemanticAnalyzer, format_errors as format_semantic_errors
from src.symbol_table import SymbolTable
from src.tac import TACError, TACGenerator


def run_demo(
    source_path: Path,
    *,
    show_blocks: bool = False,
    show_changes: bool = True,
    show_diff: bool = True,
    show_verification: bool = True,
) -> int:
    """Lex, parse, type-check, lower to TAC, optimize, and display before/after diff."""
    source_text = source_path.read_text(encoding="utf-8")
    lexer = Lexer(source_text)
    tokens = lexer.tokenize(raise_on_error=False)

    print(f"Week 8 Code Optimization Output ({source_path})\n")
    if lexer.errors:
        print(f"Lexical errors found: {len(lexer.errors)}")
        print(format_lex_errors(lexer.errors))
        return 1

    symbol_table = SymbolTable()
    parser = Parser(tokens, source=source_text, symbol_table=symbol_table)
    program = parser.parse(raise_on_error=False)
    if parser.errors:
        print(f"Syntax errors found: {len(parser.errors)}")
        print(format_parse_errors(parser.errors))
        return 1

    sem_result = SemanticAnalyzer(program, source=source_text, raise_on_error=False).analyze()
    if sem_result.errors:
        print(f"Semantic errors found: {len(sem_result.errors)}")
        print(format_semantic_errors(sem_result.errors))
        return 1

    generator = TACGenerator(symbol_table=symbol_table, semantic_result=sem_result)
    try:
        tac_program = generator.generate(program, verify=True)
    except TACError as exc:
        print(f"TAC generation error: {exc}")
        return 1

    try:
        opt_program = optimize_tac(tac_program, verify=True)
    except RuntimeError as exc:
        print(f"Optimization verification error: {exc}")
        return 1

    if show_blocks:
        print("=== Basic Blocks & Natural Loops (Before Optimization) ===")
        print(opt_program.format_blocks(after=False))
        print()

    if show_changes:
        print("=== Applied Optimizations ===")
        print(opt_program.format_changes())
        print()

    if show_diff:
        print("=== Before / After TAC Diff ===")
        print(opt_program.format_diff())
        print()

    print("=== Optimized Three-Address Code (TAC) ===")
    print(opt_program.format_tac())

    if show_verification:
        print("\n=== Optimized TAC Verification ===")
        print(opt_program.format_verification())

    print(f"\nSummary: {opt_program.format_stats()}")
    return 0 if opt_program.verification.is_valid else 1


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run Week 8 Zara TAC Optimization demo.")
    parser.add_argument(
        "source",
        nargs="?",
        default="samples/valid/week08_optimization.zara",
        help="Path to the Zara source file.",
    )
    parser.add_argument(
        "--blocks",
        action="store_true",
        default=False,
        help="Print basic blocks and detected natural loops before optimization.",
    )
    parser.add_argument(
        "--no-diff",
        dest="show_diff",
        action="store_false",
        default=True,
        help="Omit the unified before/after TAC diff.",
    )
    parser.add_argument(
        "--no-changes",
        dest="show_changes",
        action="store_false",
        default=True,
        help="Omit the itemized optimization change log.",
    )
    parser.add_argument(
        "--opt-only",
        dest="opt_only",
        action="store_true",
        default=False,
        help="Print only the optimized TAC listing and summary.",
    )
    args = parser.parse_args(argv)
    if args.opt_only:
        return run_demo(
            Path(args.source),
            show_blocks=False,
            show_changes=False,
            show_diff=False,
            show_verification=False,
        )
    return run_demo(
        Path(args.source),
        show_blocks=args.blocks,
        show_changes=args.show_changes,
        show_diff=args.show_diff,
        show_verification=True,
    )


if __name__ == "__main__":
    raise SystemExit(main())
