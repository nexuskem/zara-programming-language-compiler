# Zara Programming Language Compiler - Week 4: Syntax Analysis (Bottom-Up)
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
```

## Week 4 work

See [docs/weekly-updates/week-04.md](docs/weekly-updates/week-04.md) for the weekly implementation report.
## Project Layout
- `src/` — Compiler modules (`symbol_table.py`, `lexer.py`, `parser.py`, `week01_demo.py`, `week02_demo.py`, `week03_demo.py`, `main.py`)
- `samples/` — Valid and invalid `.zara` sample programs
- `tests/` — Unit and sample integration tests
- `docs/` — Language specification, technical report, contribution report, weekly updates, and architecture diagram (`architecture.svg`)

## Architecture

[![Zara Compiler Architecture Diagram](./docs/architecture.svg)](https://gitdiagram.com/nexuskem/zara-programming-language-compiler)

