"""CLI:  python src/main.py FILE [--trace] [--ast] [--conflicts] [--raw-conflicts] [--states]"""
import argparse, sys
from lexer import LexError
from parser import Parser, ParseError


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Zara bottom-up (SLR) parser")
    ap.add_argument("file", nargs="?", help="Zara source file")
    ap.add_argument("--trace", action="store_true", help="show shift/reduce steps")
    ap.add_argument("--ast", action="store_true", help="print the AST")
    ap.add_argument("--conflicts", action="store_true", help="conflicts + how precedence resolves them")
    ap.add_argument("--raw-conflicts", action="store_true", help="conflicts with NO precedence rules")
    ap.add_argument("--states", action="store_true", help="dump LR(0) item sets")
    a = ap.parse_args(argv)

    p = Parser(use_precedence=not a.raw_conflicts)
    if a.conflicts or a.raw_conflicts:
        print(p.table.conflict_report()); print()
    if a.states:
        print(p.table.dump_states()); print()
    if not a.file:
        return 0
    try:
        with open(a.file, encoding="utf-8") as f:
            tree = p.parse(f.read())
    except (LexError, ParseError) as e:
        if a.trace:
            print(p.trace()); print()
        print(e, file=sys.stderr)
        return 1
    if a.trace:
        print(p.trace()); print()
    if a.ast or not a.trace:
        print(tree.pretty())
    print("\nParse OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
