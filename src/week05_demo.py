"""Week 5 semantic analysis demo runner."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional

from src.lexer import Lexer, format_errors as format_lex_errors
from src.parser import Parser, format_errors as format_parse_errors
from src.semantic_analyzer import SemanticAnalyzer, format_errors as format_semantic_errors


def run_demo(source_path: Path) -> int:
    """Parse a Zara file, run semantic analysis, and print the typed symbol table."""
    source_text = source_path.read_text(encoding="utf-8")
    lexer = Lexer(source_text)
    tokens = lexer.tokenize(raise_on_error=False)

    print(f"Week 5 Semantic Analysis Output ({source_path})\n")
    if lexer.errors:
        print(f"Lexical errors found: {len(lexer.errors)}")
        print(format_lex_errors(lexer.errors))
        return 1

    parser = Parser(tokens, source=source_text)
    program = parser.parse(raise_on_error=False)
    if parser.errors:
        print(f"Syntax errors found: {len(parser.errors)}")
        print(format_parse_errors(parser.errors))
        return 1

    analyzer = SemanticAnalyzer(program, source=source_text, raise_on_error=False)
    result = analyzer.analyze()

    print("--- Typed Symbol Table ---")
    print(result.format_table())

    if result.classes:
        print("\n--- Class Hierarchy ---")
        print(result.format_classes())

    print(f"\nTotal symbols: {len(result.symbols)}")
    print(f"Total classes: {len(result.classes)}")

    if result.errors:
        print(f"\nSemantic errors found: {len(result.errors)}")
        print(format_semantic_errors(result.errors))
        return 1

    print("Semantic analysis completed with no errors.")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run Week 5 Zara semantic analysis demo.")
    parser.add_argument(
        "source",
        nargs="?",
        default="samples/valid/week05_semantics.zara",
        help="Path to the Zara source file.",
    )
    args = parser.parse_args(argv)
    return run_demo(Path(args.source))


if __name__ == "__main__":
    raise SystemExit(main())
