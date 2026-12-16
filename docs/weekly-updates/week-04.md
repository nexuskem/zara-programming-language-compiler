# Week 4 Progress Update - Syntax Analysis (Bottom-Up Parsing)

Branch: `week04/bottom-up`

## What Was Done
- Implemented `ShiftReduceParser`, `TraceStep`, `BottomUpParseError`, `parse_source_bottom_up`, and `format_trace` in [src/bottom_up_parser.py](../../src/bottom_up_parser.py).
- Added step-by-step `SHIFT` / `REDUCE` / `ACCEPT` / `ERROR` trace output and explicit shift-reduce conflict resolution for operator precedence/associativity, dangling `else`, unary vs. binary `-`, container `<>` vs. `>`, and declarations.
- Added the Week 4 demo runner and `week4` CLI command (with `--limit`) in [src/week04_demo.py](../../src/week04_demo.py) and [src/main.py](../../src/main.py).
- Added [samples/valid/week04_bottom_up.zara](../../samples/valid/week04_bottom_up.zara) and [samples/invalid/week04_bottom_up_errors.zara](../../samples/invalid/week04_bottom_up_errors.zara).
- Added unit, AST/symbol-table equivalence, and CLI integration tests in [tests/test_bottom_up_parser.py](../../tests/test_bottom_up_parser.py).

## How to Run
```bash
pytest -v
python3 -m src.main week4 samples/valid/week04_bottom_up.zara
python3 -m src.main week4 samples/invalid/week04_bottom_up_errors.zara
```

## Next (Week 5)
- Implement semantic analysis over the parsed AST and `SymbolTable` (type checking, undeclared/duplicate symbol checks, function/method call validation, and `Array`/`Stack` type consistency).
