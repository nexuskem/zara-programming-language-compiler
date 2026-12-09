"""Week 2 lexer demo runner."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional

from src.lexer import Lexer, TokenType, format_errors, format_tokens


def run_demo(source_path: Path) -> int:
    """Lex a Zara file, print its token table, and report any lexical errors."""
    source_text = source_path.read_text(encoding="utf-8")
    lexer = Lexer(source_text)
    tokens = lexer.tokenize(raise_on_error=False)

    print(f"Week 2 Lexer Output ({source_path})\n")
    print(format_tokens(tokens))

    non_eof_count = sum(1 for tok in tokens if tok.type != TokenType.EOF)
    print(f"\nTotal tokens (excluding EOF): {non_eof_count}")

    if lexer.errors:
        print(f"\nLexical errors found: {len(lexer.errors)}")
        print(format_errors(lexer.errors))
        return 1

    print("Lexical analysis completed with no errors.")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run Week 2 Zara lexer demo.")
    parser.add_argument(
        "source",
        nargs="?",
        default="samples/valid/week02_lexer.zara",
        help="Path to the Zara source file.",
    )
    args = parser.parse_args(argv)
    return run_demo(Path(args.source))


if __name__ == "__main__":
    raise SystemExit(main())
