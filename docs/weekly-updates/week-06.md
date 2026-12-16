# Week 6 Progress Update - Syntax-Directed Translation (SDT)

Branch: `week06/syntax-directed-translation`

## What Was Done
- Implemented the bottom-up Syntax-Directed Translator (`SyntaxDirectedTranslator`) with synthesized attributes (`SDTAttributes`: `.place`, `.code`, `.labels`, `.data_type`, `.rule`) in [src/sdt.py](../../src/sdt.py).
- Added SDT rules for Zara expressions (arithmetic, relational, equality, unary, chained assignment, arrays, member access, `new`), control flow (`if-else`, `while`, `do-while`, `for`), and subprograms (`function`, `method`, `return`, `call`, `call_method`, `Stack<T>` ops).
- Added step-by-step trace recording (`TraceStep`, `format_trace`) and intermediate code formatting (`format_instructions`).
- Added the Week 6 demo runner and `week6` CLI subcommand (`--trace` / `--code-only`) in [src/week06_demo.py](../../src/week06_demo.py) and [src/main.py](../../src/main.py).
- Added [samples/valid/week06_sdt.zara](../../samples/valid/week06_sdt.zara) and unit/integration tests in [tests/test_sdt.py](../../tests/test_sdt.py).
- Updated [docs/technical-report.md](../technical-report.md), [docs/contribution-report.md](../contribution-report.md), [README.md](../../README.md), and regenerated [docs/architecture.svg](../architecture.svg).

## How to Run
```bash
pytest -v
python3 -m src.main week6 samples/valid/week06_sdt.zara
python3 -m src.main week6 samples/valid/week06_sdt.zara --code-only
```

## Next (Week 7)
- Lower programs into Three-Address Code (TAC) with verified jump targets and explicit container/subprogram lowering.
