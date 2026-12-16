# Zara Programming Language Compiler

Course project for **CCS 3207 Compiler Construction** (Year 3.2).

## Overview
Zara is a C/Java-style language supporting `Integer`, `Float`, `String`, `Array<T>`, `Stack<T>`, `Void` subprograms, `if-else`, `do-while`, `for`, and OOP features, compiled in Python 3 (`>= 3.10`) down to `ZaraASM`.

See [docs/zara-spec.md](./docs/zara-spec.md) for the language specification and [PLAN.md](./PLAN.md) for the 11-week roadmap.

## Group Members

| Role | Name | Registration Number | GitHub Username |
| :--- | :--- | :--- | :--- |
| Member 1 (Leader) | | | |
| Member 2 | | | |
| Member 3 | | | |
| Member 4 | | | |
| Member 5 | | | |

## Requirements
- Python `>= 3.10` (standard library only for the compiler)
- `pytest` (optional; `unittest` from the Python standard library also works)

## Running & Testing

```bash
# Run the test suite
pytest -v
# Or using the standard library:
python3 -m unittest discover -s tests -v

# Run the Week 1 symbol table demo
python3 -m src.main week1 samples/valid/week01_symbols.zara

# Run the Week 2 lexer demo
python3 -m src.main week2 samples/valid/week02_lexer.zara

# Run the Week 3 top-down parser demo
python3 -m src.main week3 samples/valid/week03_parser.zara

# Run the Week 4 bottom-up shift-reduce parser demo
python3 -m src.main week4 samples/valid/week04_bottom_up.zara

# Run the Week 5 semantic analysis demo
python3 -m src.main week5 samples/valid/week05_semantics.zara

# Run the Week 6 syntax-directed translation demo
python3 -m src.main week6 samples/valid/week06_sdt.zara
```

## Project Layout
- `src/` — Compiler modules (`symbol_table.py`, `lexer.py`, `parser.py`, `bottom_up_parser.py`, `semantic_analyzer.py`, `sdt.py`, `week01_demo.py`, `week02_demo.py`, `week03_demo.py`, `week04_demo.py`, `week05_demo.py`, `week06_demo.py`, `main.py`)
- `samples/` — Valid and invalid `.zara` sample programs
- `tests/` — Unit and sample integration tests
- `docs/` — Language specification, technical report, contribution report, weekly updates, and architecture diagram (`architecture.svg`)

## Architecture

The Zara compiler follows a modular multi-phase pipeline orchestrated by `src/main.py`:

1. **Lexical Analysis (`src/lexer.py`)** — Scans `.zara` source into positioned tokens while flagging lexical errors.
2. **Syntax Analysis (`src/parser.py`, `src/bottom_up_parser.py`)** — Builds the typed AST and populates scoped entries in **Scoped Symbol Table (`src/symbol_table.py`)** via recursive-descent (Week 3) or shift-reduce LR parsing (Week 4).
3. **Semantic Analysis (`src/semantic_analyzer.py`)** — Performs two-pass scoped type checking, subprogram/container validation, class hierarchy verification, and multi-error recovery (Week 5).
4. **Syntax-Directed Translation (`src/sdt.py`)** — Evaluates the AST bottom-up using synthesized attributes (`.place`, `.code`, `.labels`) to emit intermediate instructions with step-by-step trace output (Week 6).

*(Auto-generated from the module import graph via `python3 scripts/update_diagram.py`)*

[![Zara Compiler Architecture Diagram](./docs/architecture.svg)](https://gitdiagram.com/nexuskem/zara-programming-language-compiler).

