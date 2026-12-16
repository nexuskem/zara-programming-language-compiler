"""Week 4 bottom-up shift-reduce (LR) parser demo runner."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional

from src.bottom_up_parser import ShiftReduceParser, format_trace
from src.lexer import Lexer, format_errors as format_lex_errors
from src.parser import format_ast, format_errors as format_parse_errors
from src.symbol_table import SymbolTable


def run_demo(source_path: Path, *, max_trace_steps: Optional[int] = None) -> int:
    """Lex and parse a Zara file bottom-up, print SHIFT/REDUCE/ACCEPT trace, and output AST."""
    source_text = source_path.read_text(encoding="utf-8")
    lexer = Lexer(source_text)
    tokens = lexer.tokenize(raise_on_error=False)

    print(f"Week 4 Bottom-Up Shift-Reduce (LR) Parser Output ({source_path})\n")
    if lexer.errors:
        print(f"Lexical errors found: {len(lexer.errors)}")
        print(format_lex_errors(lexer.errors))
        return 1

    symbol_table = SymbolTable()
    parser = ShiftReduceParser(tokens, source=source_text, symbol_table=symbol_table)
    program = parser.parse(raise_on_error=False)

    print("--- Shift-Reduce Parsing Trace ---")
    print(format_trace(parser.trace, limit=max_trace_steps))
    print(f"\nTotal trace steps: {len(parser.trace)}")

    print("\n--- Reduced AST ---")
    print(format_ast(program))

    scopes = list(dict.fromkeys(entry.scope for entry in symbol_table.all_symbols()))
    print(f"\nTop-level AST nodes: {len(program.body)}")
    if scopes:
        print(f"Recorded scopes: {', '.join(scopes)}")

    if parser.errors:
        print(f"\nSyntax errors found: {len(parser.errors)}")
        print(format_parse_errors(parser.errors))
        return 1

    print("Bottom-up shift-reduce syntax analysis completed with no errors.")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run Week 4 Zara bottom-up parser demo.")
    parser.add_argument(
        "source",
        nargs="?",
        default="samples/valid/week04_bottom_up.zara",
        help="Path to the Zara source file.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional maximum number of trace rows to print.",
    )
    args = parser.parse_args(argv)
    return run_demo(Path(args.source), max_trace_steps=args.limit)


if __name__ == "__main__":
    raise SystemExit(main())