# Week 10 Progress Update - Machine Code Generation (`ZaraASM`)

Branch: `week10/machine-code-generation`

## What Was Done
- Split target machine code generation into clean, focused modules:
  - [src/zara_asm.py](../../src/zara_asm.py) — `ZaraASM` instruction model, `ClassLayout`, `FrameLayout`, `AsmProgram`, and listing/layout formatters.
  - [src/asm_layout.py](../../src/asm_layout.py) — class field offset layout, inherited method dispatch tables (vtables), global variables, interned string literals, and FP-relative stack frame analysis.
  - [src/codegen.py](../../src/codegen.py) — `ZaraCodeGenerator` lowering both raw Week 7 TAC and Week 8 optimized TAC into register-based `ZaraASM` (`R0`–`R3`, `FP`, `SP`, `MOV`, `LOAD`, `STORE`, `LOAD_ADDR`, `MUL`, `DIV`, `SUB`, `ADD`, `NEG`, `CMP`, `JMP`, `JG`, `JEQ`, `JNE`, `PUSH`, `POP`, `ALLOC_ARRAY`, `ALLOC_STACK`, `STACK_*`, `ALLOC_OBJ`, `CALL`, `CALL_VIRTUAL`, `RET`, `HALT`).
  - [src/zara_vm.py](../../src/zara_vm.py) — lightweight `ZaraVM` interpreter used to execute and verify generated `ZaraASM` programs (including virtual method dispatch through class vtables).
- Added the Week 10 demo runner and `week10` CLI subcommand (`--optimize`, `--layouts`, `--run`, `--out`) in [src/week10_demo.py](../../src/week10_demo.py) and [src/main.py](../../src/main.py).
- Added [samples/valid/week10_codegen.zara](../../samples/valid/week10_codegen.zara) covering arithmetic expressions, `if-else`, `for`, `while`, `do-while`, arrays, stacks, functions, object creation, inheritance, and polymorphic method dispatch.
- Added unit, VM-execution, equivalence, sample, and CLI tests in [tests/test_codegen.py](../../tests/test_codegen.py).
- Updated [README.md](../../README.md), [docs/technical-report.md](../technical-report.md), [docs/contribution-report.md](../contribution-report.md), and regenerated [docs/architecture.svg](../architecture.svg).

## Verification
- `python3 -m unittest discover -s tests` passes all tests (including all valid Week 1–10 samples compiling cleanly to `ZaraASM`, and `week09_oop.zara` + `week10_codegen.zara` executing cleanly on `ZaraVM`).
- Raw TAC vs Week 8 optimized TAC both execute to the exact same result (`Return value (R0): 96`, executing 490 vs 484 VM steps on `samples/valid/week10_codegen.zara`).

## How to Run
```bash
pytest -v
python3 -m src.main week10 samples/valid/week10_codegen.zara
python3 -m src.main week10 samples/valid/week10_codegen.zara --layouts --run
python3 -m src.main week10 samples/valid/week10_codegen.zara --optimize --run
```

## Next (Week 11)
- Unify lexical, syntax, and semantic error handling and recovery, and finalize the integrated compiler demo.
