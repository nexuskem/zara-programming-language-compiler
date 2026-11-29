# Zara Programming Language Compiler - Technical Report

This report tracks the design and implementation of each compiler phase across Weeks 1 to 11.

---

## 1. Architecture Overview

The compiler is structured as Python modules under `src/`:
- Language spec: [docs/zara-spec.md](./zara-spec.md)
- Symbol table (`src/symbol_table.py`): scoped symbol storage used across front-end and semantic passes
- Upcoming phases: lexer (Week 2), top-down and bottom-up parsers (Weeks 3-4), semantic analyzer (Week 5), SDT and TAC (Weeks 6-7), optimizer (Week 8), OOP extensions (Week 9), target assembly codegen (Week 10), and error recovery (Week 11)

---

## 2. Week 1: Symbol Table

### Data Model
Each declared identifier is stored as a `SymbolEntry` with:
- `name`, `kind` (`variable`, `parameter`, `function`, `method`, `class`)
- `data_type` (`Integer`, `Float`, `String`, `Array`, `Stack`, `Void`)
- `element_type` (for `Array<T>` and `Stack<T>`) and `size` (for `Array`)
- `parameters` and `return_type` for functions and methods
- `scope`, `scope_level`, `value`, `initialized`, `line`/`column`, and `metadata`

### Scope Handling and Operations
`SymbolTable` keeps a stack of active scopes starting at `global` (level `0`), plus a list of all created scopes so exited function/block tables can still be inspected after a run:
- `add` (`insert`): validates the type via `parse_type_spec`, checks for duplicates in the same scope (`DuplicateSymbolError`), and stores the entry.
- `update`: locates the nearest visible symbol (or a specific named scope) and updates fields like `value`, `initialized`, `size`, or `metadata`.
- `search` / `get`: walks active scopes from innermost to global, with optional `current_scope_only=True` or `scope=...`.
- `retrieve`: returns the `SymbolEntry` or raises `SymbolNotFoundError`.

### Week 1 Testing
`samples/valid/week01_symbols.zara` declares global variables for all five types along with four functions (`computeScaledScore`, `recordSubmission`, `evaluateCohort`, `main`), demonstrating subprogram parameters, variable shadowing, nested `if`/`else` scopes, and updates. Both unit tests and sample verification tests live in `tests/test_symbol_table.py`.
