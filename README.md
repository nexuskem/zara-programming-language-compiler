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
```

## Project Layout
- `src/` — Compiler modules (`symbol_table.py`, `lexer.py`, `week01_demo.py`, `week02_demo.py`, `main.py`)
- `samples/` — Valid and invalid `.zara` sample programs
- `tests/` — Unit and sample integration tests
- `docs/` — Language specification, technical report, contribution report, and weekly updates

## Architecture

[![Architecture diagram of nexuskem/zara-programming-language-compiler](https://gitdiagram.com/nexuskem/zara-programming-language-compiler/diagram.png?v=355e0f8c)](https://gitdiagram.com/nexuskem/zara-programming-language-compiler?utm_source=readme&utm_medium=picture)

Interactive diagram: [gitdiagram.com/nexuskem/zara-programming-language-compiler](https://gitdiagram.com/nexuskem/zara-programming-language-compiler) (automatically cache-busted on pushes to `main` via [update-diagram.yml](./.github/workflows/update-diagram.yml); click **Regenerate** on GitDiagram after major updates to rebuild the hosted image).
