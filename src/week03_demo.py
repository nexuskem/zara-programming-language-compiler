"""Week 3 top-down recursive descent parser demo runner."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional

from src.lexer import Lexer, format_errors as format_lex_errors
from src.parser import Parser, format_ast, format_errors as format_parse_errors
from src.symbol_table import SymbolTable


def run_demo(source_path: Path) -> int:
    """Lex and parse a Zara file, print its AST, and report any syntax errors."""
    source_text = source_path.read_text(encoding="utf-8")
    lexer = Lexer(source_text)
    tokens = lexer.tokenize(raise_on_error=False)

    print(f"Week 3 Top-Down Parser Output ({source_path})\n")
    if lexer.errors:
        print(f"Lexical errors found: {len(lexer.errors)}")
        print(format_lex_errors(lexer.errors))
        return 1

    symbol_table = SymbolTable()
    parser = Parser(tokens, source=source_text, symbol_table=symbol_table)
    program = parser.parse(raise_on_error=False)

    print(format_ast(program))
    scopes = list(dict.fromkeys(entry.scope for entry in symbol_table.all_symbols()))
    print(f"\nTop-level AST nodes: {len(program.body)}")
    if scopes:
        print(f"Recorded scopes: {', '.join(scopes)}")

    if parser.errors:
        print(f"\nSyntax errors found: {len(parser.errors)}")
        print(format_parse_errors(parser.errors))
        return 1

    print("Top-down syntax analysis completed with no errors.")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run Week 3 Zara top-down parser demo.")
    parser.add_argument(
        "source",
        nargs="?",
        default="samples/valid/week03_parser.zara",
        help="Path to the Zara source file.",
    )
    args = parser.parse_args(argv)
    return run_demo(Path(args.source))


if __name__ == "__main__":
    raise SystemExit(main())
