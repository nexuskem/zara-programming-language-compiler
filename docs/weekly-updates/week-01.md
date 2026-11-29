# Week 1 Progress Update - Compiler Overview and Symbol Table

Branch: `week01/symbol-table`

## What Was Done
- Documented our Python 3 tooling and C/Java-style Zara syntax in [docs/zara-spec.md](../zara-spec.md).
- Implemented `SymbolTable` in [src/symbol_table.py](../../src/symbol_table.py) supporting `Integer`, `Float`, `String`, `Array`, `Stack`, and `Void`, with `add`, `update`, `search`, `retrieve`, and nested scopes.
- Added the Week 1 declaration loader and CLI demo in [src/week01_demo.py](../../src/week01_demo.py) and [src/main.py](../../src/main.py).
- Wrote [samples/valid/week01_symbols.zara](../../samples/valid/week01_symbols.zara) covering all five Zara data types, subprograms, parameter shadowing, nested `if`/`else` blocks, and variable updates.
- Added unit and sample integration tests in [tests/test_symbol_table.py](../../tests/test_symbol_table.py).

## How to Run
```bash
pytest -v
python3 -m src.main week1 samples/valid/week01_symbols.zara
```

## Next (Week 2)
- Build the regex lexer in `src/lexer.py` based on [docs/zara-spec.md](../zara-spec.md).
- Fill in member names, registration numbers, and role assignments in [README.md](../../README.md) and [docs/contribution-report.md](../contribution-report.md).
