# Group Contribution Report

Course: CCS 3207 Compiler Construction
Project: Zara Programming Language Compiler

## Group Members

| Role | Name | Registration Number | GitHub Username |
| :--- | :--- | :--- | :--- |
| Member 1 (Leader) | | | |
| Member 2 | | | |
| Member 3 | | | |
| Member 4 | | | |
| Member 5 | | | |

## Weekly Log

### Week 1 - Overview of Compilers and Symbol Table (`week01/symbol-table`)
- Code: `src/symbol_table.py`, `src/week01_demo.py`, `src/main.py`
- Samples and tests: `samples/valid/week01_symbols.zara`, `tests/test_symbol_table.py`
- Docs: `docs/zara-spec.md`, `docs/technical-report.md`, `docs/weekly-updates/week-01.md`
- Member commits / PR notes: Merged into `main` via PR #1 (`week01/symbol-table`); follow-up fixes pushed to `week01/symbol-table`.

### Week 2 - Lexical Analysis (`week02/lexer`)
- Code: `src/lexer.py`, `src/week02_demo.py`, `src/main.py`
- Samples and tests: `samples/valid/week02_lexer.zara`, `samples/invalid/week02_lexical_errors.zara`, `samples/invalid/week02_unclosed_comment.zara`, `tests/test_lexer.py`
- Docs: `docs/zara-spec.md`, `docs/technical-report.md`, `docs/weekly-updates/week-02.md`
- Member commits / PR notes: Implemented on `week02/lexer`.

### Week 3 - Syntax Analysis: Top-Down Parsing (`week03/syntax-analysis-top-down`)
- Code: `src/parser.py`, `src/week03_demo.py`, `src/main.py`
- Samples and tests: `samples/valid/week03_parser.zara`, `samples/invalid/week03_syntax_errors.zara`, `tests/test_parser.py`
- Docs: `docs/technical-report.md`, `docs/contribution-report.md`, `docs/weekly-updates/week-03.md`, `README.md`
- Member commits / PR notes: Prepared locally on `week03/syntax-analysis-top-down` (not pushed).

### Week 4 - Syntax Analysis: Bottom-Up Parsing (`week04/bottom-up`)
- Code: `src/bottom_up_parser.py`, `src/week04_demo.py`, `src/main.py`
- Samples and tests: `samples/valid/week04_bottom_up.zara`, `samples/invalid/week04_bottom_up_errors.zara`, `tests/test_bottom_up_parser.py`
- Docs: `docs/technical-report.md`, `docs/contribution-report.md`, `docs/weekly-updates/week-04.md`, `docs/architecture.svg`, `README.md`
- Member commits / PR notes: Shift-reduce LR parser, trace formatter, conflict resolution, and Week 1–4 AST/symbol-table parity verified.

### Week 5 - Semantic Analysis (`week05/semantic-analysis`)
- Code: `src/semantic_analyzer.py`, `src/week05_demo.py`, `src/main.py`
- Samples and tests: `samples/valid/week05_semantics.zara`, `samples/invalid/week05_semantic_errors.zara`, `tests/test_semantic_analyzer.py`
- Docs: `docs/technical-report.md`, `docs/contribution-report.md`, `docs/weekly-updates/week-05.md`, `docs/architecture.svg`, `README.md`
- Member commits / PR notes: Scoped type checker with declaration, expression, subprogram, class, array, and stack validation, multi-error recovery, and the `week5` CLI/demo.

### Week 6 - Syntax-Directed Translation (`week06/syntax-directed-translation`)
- Code: `src/sdt.py`, `src/week06_demo.py`, `src/main.py`
- Samples and tests: `samples/valid/week06_sdt.zara`, `tests/test_sdt.py`
- Docs: `docs/technical-report.md`, `docs/contribution-report.md`, `docs/weekly-updates/week-06.md`, `docs/architecture.svg`, `README.md`
- Member commits / PR notes: Implemented on `week06/syntax-directed-translation`.

### Week 7 - Intermediate Representation: Three-Address Code (`week07/intermediate-representation`)
- Code: `src/tac_ir.py`, `src/tac_verifier.py`, `src/tac.py`, `src/week07_demo.py`, `src/main.py`
- Samples and tests: `samples/valid/week07_tac.zara`, `tests/test_tac.py`
- Docs: `docs/technical-report.md`, `docs/contribution-report.md`, `docs/weekly-updates/week-07.md`, `docs/architecture.svg`, `README.md`
- Member commits / PR notes: Quadruple-based TAC generator, explicit array/stack/method lowering, jump-target and call-arity verification, quadruple table formatter, and `week7` CLI/demo.

### Week 8 - Code Optimization (`week08/code-optimization`)
- Code: `src/cfg.py`, `src/optimizer.py`, `src/week08_demo.py`, `src/main.py`
- Samples and tests: `samples/valid/week08_optimization.zara`, `tests/test_optimizer.py`
- Docs: `docs/technical-report.md`, `docs/contribution-report.md`, `docs/weekly-updates/week-08.md`, `docs/architecture.svg`, `README.md`
- Member commits / PR notes: Basic-block CFG and natural loop detection, constant folding with intra-block propagation, liveness-based dead code and unreachable block elimination, loop-invariant code motion with preheader creation, unified before/after TAC diff, and `week8` CLI/demo.

### Week 10 - Machine Code Generation (`week10/machine-code-generation`)
- Code: `src/zara_asm.py`, `src/asm_layout.py`, `src/codegen.py`, `src/zara_vm.py`, `src/week10_demo.py`, `src/main.py`
- Samples and tests: `samples/valid/week10_codegen.zara`, `tests/test_codegen.py`
- Docs: `docs/technical-report.md`, `docs/contribution-report.md`, `docs/weekly-updates/week-10.md`, `docs/architecture.svg`, `README.md`
- Member commits / PR notes: Split `ZaraASM` backend into IR/formatters, class/vtable and stack frame layout analysis, TAC-to-`ZaraASM` lowering (raw and optimized TAC), lightweight `ZaraVM` runtime verifier, `week10` CLI/demo (`--optimize`, `--layouts`, `--run`, `--out`), and end-to-end tests.
