"""Week 6 Syntax-Directed Translation (SDT) demo runner."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional

from src.lexer import Lexer, format_errors as format_lex_errors
from src.parser import Parser, format_errors as format_parse_errors
from src.sdt import (
    SDTError,
    SyntaxDirectedTranslator,
    format_instructions,
    format_trace,
)
from src.semantic_analyzer import SemanticAnalyzer, format_errors as format_semantic_errors
from src.symbol_table import SymbolTable


def run_demo(source_path: Path, *, show_trace: bool = True) -> int:
    """Lex, parse, and translate a Zara file using SDT synthesized attributes."""
    source_text = source_path.read_text(encoding="utf-8")
    lexer = Lexer(source_text)
    tokens = lexer.tokenize(raise_on_error=False)

    print(f"Week 6 Syntax-Directed Translation Output ({source_path})\n")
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

    translator = SyntaxDirectedTranslator(symbol_table=symbol_table)
    try:
        result = translator.translate(program)
    except SDTError as exc:
        print(f"SDT error: {exc}")
        return 1

    if show_trace:
        print("=== SDT Step-by-Step Attribute Trace ===")
        print(format_trace(result.trace))
        print()

    print("=== Generated Intermediate Instructions ===")
    print(format_instructions(result.instructions))
    print(
        f"\nSummary: {len(result.instructions)} instruction(s), "
        f"{result.temp_count} temp(s), {result.label_count} label(s), "
        f"{len(result.trace)} SDT step(s)."
    )
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run Week 6 Zara SDT demo.")
    parser.add_argument(
        "source",
        nargs="?",
        default="samples/valid/week06_sdt.zara",
        help="Path to the Zara source file.",
    )
    parser.add_argument(
        "--trace",
        dest="show_trace",
        action="store_true",
        default=True,
        help="Print step-by-step SDT attribute evaluation trace (default).",
    )
    parser.add_argument(
        "--code-only",
        dest="show_trace",
        action="store_false",
        help="Print only the final intermediate instructions without the trace.",
    )
    args = parser.parse_args(argv)
    return run_demo(Path(args.source), show_trace=args.show_trace)


if __name__ == "__main__":
    raise SystemExit(main())
