# Week 2 Progress Update - Lexical Analysis

Branch: `week02/lexer`

## What Was Done
- Documented all Zara token types and matching precedence rules in [docs/zara-spec.md](../zara-spec.md).
- Implemented the regex-based `Lexer`, `Token`, `TokenType`, and error reporting classes in [src/lexer.py](../../src/lexer.py).
- Added the Week 2 lexer demo runner and `week2` CLI command in [src/week02_demo.py](../../src/week02_demo.py) and [src/main.py](../../src/main.py).
- Added [samples/valid/week02_lexer.zara](../../samples/valid/week02_lexer.zara) covering all keywords, types, operators, delimiters, comments, and literals, plus invalid samples under [samples/invalid/](../../samples/invalid/).
- Added unit and sample tests in [tests/test_lexer.py](../../tests/test_lexer.py).

## How to Run
```bash
pytest -v
python3 -m src.main week2 samples/valid/week02_lexer.zara
python3 -m src.main week2 samples/invalid/week02_lexical_errors.zara
```

## Next (Week 3)
- Build the recursive descent parser in `src/parser.py` using tokens from `src/lexer.py` and scopes from `src/symbol_table.py`.
