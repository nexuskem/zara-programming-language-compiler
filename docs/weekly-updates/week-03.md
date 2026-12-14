# Week 3 Progress Update - Syntax Analysis (Top-Down Parsing)

Branch: `week03/syntax-analysis-top-down`

## What Was Done
- Defined the left-recursion-free Zara grammar and AST node hierarchy in [src/parser.py](../../src/parser.py).
- Implemented the recursive descent `Parser` consuming tokens from [src/lexer.py](../../src/lexer.py) and populating scoped declarations in [src/symbol_table.py](../../src/symbol_table.py).
- Added support for declarations, expressions (with Zara's full precedence and associativity), `if-else`, `for`, `do-while`, `while`, `return`, functions, classes/methods, and panic-mode error recovery.
- Added the Week 3 demo runner and `week3` CLI command in [src/week03_demo.py](../../src/week03_demo.py) and [src/main.py](../../src/main.py).
- Added [samples/valid/week03_parser.zara](../../samples/valid/week03_parser.zara) and [samples/invalid/week03_syntax_errors.zara](../../samples/invalid/week03_syntax_errors.zara).
- Added unit and integration tests in [tests/test_parser.py](../../tests/test_parser.py).

## How to Run
```bash
pytest -v tests/test_parser.py tests/test_lexer.py tests/test_symbol_table.py
python3 -m src.main week3 samples/valid/week03_parser.zara
python3 -m src.main week3 samples/invalid/week03_syntax_errors.zara
```

## Next (Week 4)
- Implement the bottom-up Shift-Reduce / LR parser with parsing trace output and conflict-resolution notes.
