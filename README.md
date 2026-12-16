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
python3 -m src.main week4 samples/valid/week04_bottom_up.zara --limit 25

# Run error-reporting demos on invalid samples
python3 -m src.main week2 samples/invalid/week02_lexical_errors.zara
python3 -m src.main week3 samples/invalid/week03_syntax_errors.zara
python3 -m src.main week4 samples/invalid/week04_bottom_up_errors.zara

# Verify or regenerate docs/architecture.svg
python3 scripts/update_diagram.py --check
```

## Project Layout
- `src/` — Compiler modules (`symbol_table.py`, `lexer.py`, `parser.py`, `bottom_up_parser.py`, `week01_demo.py`, `week02_demo.py`, `week03_demo.py`, `week04_demo.py`, `main.py`)
- `samples/` — Valid and invalid `.zara` sample programs
- `tests/` — Unit and sample integration tests
- `scripts/` — Tooling scripts (`update_diagram.py` to generate and verify `docs/architecture.svg`)
- `docs/` — Language specification, technical report, contribution report, weekly updates, and architecture diagram (`architecture.svg`)

## Architecture

The front-end pipeline currently implemented across Weeks 1–4 flows from the CLI entry point (`src/main.py`) through the weekly runners into four core modules:
1. **Symbol Table (`src/symbol_table.py`)** — Lexically scoped symbol storage (`global`, subprogram, class, and block scopes) for `Integer`, `Float`, `String`, `Array<T>`, `Stack<T>`, and `Void`.
2. **Lexer (`src/lexer.py`)** — Longest-match regex tokenizer producing positioned `Token` streams with multi-error lexical recovery.
3. **Top-Down Parser (`src/parser.py`)** — Left-recursion-free LL recursive descent parser building the AST and populating `SymbolTable` scopes.
4. **Bottom-Up Parser (`src/bottom_up_parser.py`)** — Shift-reduce (LR) parser producing matching ASTs, `SymbolTable` scopes, conflict resolution (precedence, associativity, dangling `else`), and step-by-step `SHIFT`/`REDUCE`/`ACCEPT`/`ERROR` traces.

[![Zara Compiler Architecture Diagram](./docs/architecture.svg)](https://gitdiagram.com/nexuskem/zara-programming-language-compiler).

