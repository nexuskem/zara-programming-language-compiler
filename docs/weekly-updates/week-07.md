# Week 7 Progress Update - Intermediate Representation (TAC)

Branch: `week07/intermediate-representation`

## What Was Done
- Implemented the Three-Address Code (TAC) IR models and formatters in [src/tac_ir.py](../../src/tac_ir.py), the TAC verifier (`verify_tac`) in [src/tac_verifier.py](../../src/tac_verifier.py), and the AST-to-TAC generator (`TACGenerator`) in [src/tac.py](../../src/tac.py).
- Lowered arithmetic/unary/relational operations, control structures (`if-else`, `while`, `do-while`, `for`), subprograms/methods (`func_begin`, `func_end`, `receive`, `param`, `call`, `call_method`, `return`), object instantiation (`new`), member access, arrays (`alloc_array`, `arr_load`, `arr_store`), and stacks (`alloc_stack`, `stack_push`, `stack_pop`, `stack_peek`, `stack_empty`) into typed quadruple instructions.
- Added TAC verification checking label uniqueness, jump target resolution, subprogram-boundary jump safety, operand discipline, and `param`/`call` arity matching, along with `format_tac()`, `format_quadruples()`, and `format_verification()`.
- Added the Week 7 demo runner and `week7` CLI subcommand (`--quads` / `--tac-only`) in [src/week07_demo.py](../../src/week07_demo.py) and [src/main.py](../../src/main.py).
- Added [samples/valid/week07_tac.zara](../../samples/valid/week07_tac.zara) and unit/integration tests in [tests/test_tac.py](../../tests/test_tac.py).
- Updated [docs/technical-report.md](../technical-report.md), [docs/contribution-report.md](../contribution-report.md), [README.md](../../README.md), and regenerated [docs/architecture.svg](../architecture.svg).

## How to Run
```bash
pytest -v
python3 -m src.main week7 samples/valid/week07_tac.zara
python3 -m src.main week7 samples/valid/week07_tac.zara --quads
python3 -m src.main week7 samples/valid/week07_tac.zara --tac-only
```

## Next (Week 8)
- Split the generated TAC stream into basic blocks and implement constant folding, dead code elimination, and loop-invariant code motion with before/after diffs.
