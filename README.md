# Zara Programming Language Compiler

Course project for **CCS 3207 Compiler Construction** (Year 3.2).

## Overview
Zara is a C/Java-style language supporting `Integer`, `Float`, `String`, `Array<T>`, `Stack<T>`, `Void` subprograms, `if-else`, `do-while`, `for`, and OOP features, compiled in Python 3 (`>= 3.10`) down to `ZaraASM`.

See [docs/zara-spec.md](./docs/zara-spec.md) for the language specification and [PLAN.md](./PLAN.md) for the 11-week roadmap.

## Architecture

[![Interactive GitDiagram](https://img.shields.io/badge/GitDiagram-Interactive%20Architecture-7c3aed?logo=mermaid&logoColor=white)](https://gitdiagram.com/nexuskem/zara-programming-language-compiler)

Interactive diagram: [gitdiagram.com/nexuskem/zara-programming-language-compiler](https://gitdiagram.com/nexuskem/zara-programming-language-compiler) — the module diagram below is auto-updated on pushes to `main` via [update-diagram.yml](./.github/workflows/update-diagram.yml) (or locally with `python3 scripts/update_diagram.py`).

<!-- ARCHITECTURE_DIAGRAM:START -->
```mermaid
flowchart TD
    user(("Developer / CLI"))
    mod_lexer["Lexer<br/>[src/lexer.py]"]
    mod_main["CLI Entry<br/>[src/main.py]"]
    mod_symbol_table[("Symbol Table<br/>[src/symbol_table.py]")]
    mod_week01_demo["Week01 Demo<br/>[src/week01_demo.py]"]
    mod_week02_demo["Week02 Demo<br/>[src/week02_demo.py]"]
    user -->|"week1, week2"| mod_main
    mod_main --> mod_week01_demo
    mod_main --> mod_week02_demo
    mod_week01_demo --> mod_symbol_table
    mod_week02_demo --> mod_lexer
    click mod_lexer "https://github.com/nexuskem/zara-programming-language-compiler/blob/main/src/lexer.py"
    click mod_main "https://github.com/nexuskem/zara-programming-language-compiler/blob/main/src/main.py"
    click mod_symbol_table "https://github.com/nexuskem/zara-programming-language-compiler/blob/main/src/symbol_table.py"
    click mod_week01_demo "https://github.com/nexuskem/zara-programming-language-compiler/blob/main/src/week01_demo.py"
    click mod_week02_demo "https://github.com/nexuskem/zara-programming-language-compiler/blob/main/src/week02_demo.py"
    classDef toneIndigo fill:#e0e7ff,stroke:#4f46e5,stroke-width:1.5px,color:#312e81
    classDef toneAmber fill:#fef3c7,stroke:#d97706,stroke-width:1.5px,color:#78350f
    classDef toneTeal fill:#ccfbf1,stroke:#0f766e,stroke-width:1.5px,color:#134e4a
    class user toneIndigo
    class mod_lexer,mod_main,mod_week01_demo,mod_week02_demo toneTeal
    class mod_symbol_table toneAmber
```
<!-- ARCHITECTURE_DIAGRAM:END -->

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
