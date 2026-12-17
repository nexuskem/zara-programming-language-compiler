"""Week 7 Three-Address Code (TAC) demo runner."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional

from src.lexer import Lexer, format_errors as format_lex_errors
from src.parser import Parser, format_errors as format_parse_errors
from src.semantic_analyzer import SemanticAnalyzer, format_errors as format_semantic_errors
from src.symbol_table import SymbolTable
from src.tac import TACError, TACGenerator


def run_demo(
    source_path: Path,
    *,
    show_quads: bool = False,
    show_verification: bool = True,
) -> int:
    """Lex, parse, type-check, and lower a Zara file into verified TAC."""
    source_text = source_path.read_text(encoding="utf-8")
    lexer = Lexer(source_text)
    tokens = lexer.tokenize(raise_on_error=False)

    print(f"Week 7 Three-Address Code (TAC) Output ({source_path})\n")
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
        tac_program = generator.generate(program, verify=False)
    except TACError as exc:
        print(f"TAC generation error: {exc}")
        return 1

    print("=== Generated Three-Address Code (TAC) ===")
    print(tac_program.format_tac())

    if show_quads:
        print("\n=== Quadruple Representation ===")
        print(tac_program.format_quadruples())

    if show_verification:
        print("\n=== TAC Verification ===")
        print(tac_program.format_verification())

    counts = tac_program.verification.instruction_counts
    print(
        f"\nSummary: {len(tac_program.instructions)} instruction(s), "
        f"{len(tac_program.subprograms)} subprogram(s), "
        f"{tac_program.temp_count} temp(s), {tac_program.label_count} label(s) "
        f"[arith/logic={counts['arithmetic_logic']}, assign={counts['assignment_member']}, "
        f"containers={counts['container_object']}, flow={counts['control_flow']}, "
        f"calls={counts['subprogram_call']}]."
    )
    return 0 if tac_program.verification.is_valid else 1


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run Week 7 Zara Three-Address Code demo.")
    parser.add_argument(
        "source",
        nargs="?",
        default="samples/valid/week07_tac.zara",
        help="Path to the Zara source file.",
    )
    parser.add_argument(
        "--quads",
        action="store_true",
        default=False,
        help="Also print the indexed quadruple table.",
    )
    parser.add_argument(
        "--tac-only",
        dest="show_verification",
        action="store_false",
        default=True,
        help="Print only the TAC listing and summary without the verification report.",
    )
    args = parser.parse_args(argv)
    return run_demo(
        Path(args.source),
        show_quads=args.quads,
        show_verification=args.show_verification,
    )


if __name__ == "__main__":
    raise SystemExit(main())
