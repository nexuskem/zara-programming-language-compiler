# Zara Programming Language Compiler - Technical Report

This report tracks the design and implementation of each compiler phase across Weeks 1 to 11.

---

## 1. Architecture Overview

The compiler is structured as Python modules under `src/`:
- Language spec: [docs/zara-spec.md](./zara-spec.md)
- Symbol table (`src/symbol_table.py`): scoped symbol storage used across front-end and semantic passes
- Lexer (`src/lexer.py`): regex-based scanner converting `.zara` source text into positioned tokens
- Top-down parser (`src/parser.py`): recursive descent parser converting tokens into an AST and populating scopes in `SymbolTable`
- Syntax-directed translator (`src/sdt.py`): post-order attribute evaluator computing synthesized `.place`, `.code`, and control-flow labels
- Upcoming phases: bottom-up parser (Week 4), semantic analyzer (Week 5), TAC lowering (Week 7), optimizer (Week 8), OOP extensions (Week 9), target assembly codegen (Week 10), and error recovery (Week 11)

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

---

## 3. Week 2: Lexical Analysis

### Token Model and Pattern Ordering
`src/lexer.py` defines `TokenType`, `Token(type, lexeme, line, column, literal)`, and `Lexer`, driven by a single compiled regular-expression table (`_TOKEN_SPEC`). Patterns are ordered longest-match-first so lexical ambiguities resolve cleanly:
- Single-line (`// ...`) and multi-line (`/* ... */`) comments are consumed before `/` (division).
- `==` is matched before `=`.
- Malformed numbers (`12.`, `.5`, `12.3.4`, `42abc`) are matched and flagged before `FLOAT_LITERAL` and `INT_LITERAL`, and floats are matched before integers.
- Full identifier words (`[A-Za-z_][A-Za-z0-9_]*`) are matched before checking the `KEYWORDS` map so identifiers like `ifCount` are not split at keyword prefixes.

### Error Detection and Week 2 Testing
When scanning fails on unexpected characters, malformed numbers, unclosed string literals, or unclosed block comments, `Lexer` records a `LexicalError` with exact 1-based line and column coordinates and continues scanning the rest of the file. Calling `tokenize()` raises `LexerError` if any errors were collected, while `tokenize(raise_on_error=False)` returns the token stream alongside `lexer.errors` for reporting. Unit and sample integration tests live in `tests/test_lexer.py` against `samples/valid/week02_lexer.zara` and `samples/invalid/`.

---

## 4. Week 3: Syntax Analysis – Top-Down Parsing

### Grammar Transformation and AST Model
`src/parser.py` implements an LL recursive descent parser (`Parser`) over the `Token` stream produced by `src/lexer.py`. Left recursion is eliminated across binary and postfix productions by factoring each precedence level into iterative `while` loops:
- `assignment` (`=`, right-associative) -> `equality` (`==`) -> `relational` (`>`) -> `additive` (`-`) -> `multiplicative` (`*`, `/`) -> `unary` (`-`) -> `postfix` (`()`, `[]`, `.`) -> `primary`.
- Statements cover blocks (`{ ... }`), declarations (`Integer`, `Float`, `String`, `Array<T>`, `Stack<T>`, class types), `if-else` (resolving dangling `else` to the nearest `if`), `for`, `do-while`, `while`, `return`, and expression statements.
- Top-level declarations cover functions, classes (`extends`), and methods, producing typed frozen `@dataclass` AST nodes (`Program`, `VarDecl`, `FunctionDecl`, `ClassDecl`, `MethodDecl`, `IfStmt`, `ForStmt`, `DoWhileStmt`, `BinaryExpr`, `AssignExpr`, `CallExpr`, `IndexExpr`, `MemberExpr`, etc.).

### Symbol Table Integration, Recovery, and Testing
When passed an optional `SymbolTable`, `Parser` opens and closes scopes for classes, functions, methods, blocks, and `for` headers while recording declared symbols and parameters. On syntax errors, `Parser` records `SyntaxErrorItem` entries with line/column coordinates and recovers via panic-mode synchronization to `;`, `}`, or statement/declaration starters so multiple errors are collected in one pass when `raise_on_error=False`. Tests live in `tests/test_parser.py` alongside `samples/valid/week03_parser.zara` and `samples/invalid/week03_syntax_errors.zara`.

---

## 5. Week 6: Syntax-Directed Translation (SDT)

### Synthesized Attributes and Translation Rules
`src/sdt.py` defines `SDTAttributes(place, code, labels, data_type, rule)` and `SyntaxDirectedTranslator`, which evaluates the AST bottom-up (post-order) to synthesize intermediate instructions:
- **Expressions (`LiteralExpr`, `IdentifierExpr`, `UnaryExpr`, `BinaryExpr`, `AssignExpr`, `IndexExpr`, `MemberExpr`, `ArrayLiteral`, `NewExpr`)**: Primary nodes synthesize their `.place` directly without emitting instructions; composite expressions allocate fresh temporaries (`t0`, `t1`, ...) and synthesize `.code` by concatenating child `.code` sequences with the new instruction. Array stores (`scores[i] = ...`) and member stores (`this.mark = ...`) evaluate index/object subexpressions without emitting spurious reads.
- **Control Flow & Loops (`IfStmt`, `WhileStmt`, `DoWhileStmt`, `ForStmt`)**: Control constructs synthesize fresh labels (`L0`, `L1`, ...) mapped by role (`begin`, `cond`, `false`, `next`) and emit conditional/unconditional jumps (`ifFalse ... goto`, `if ... goto`, `goto`) around translated child blocks.
- **Subprograms & Calls (`FunctionDecl`, `MethodDecl`, `ReturnStmt`, `CallExpr`)**: Subprograms emit entry/exit labels (`func_<name>:`, `end_func_<name>:`) and `receive` parameter bindings; `Void` functions automatically ensure a trailing `return`. Call sites evaluate all arguments first, emit `param` directives, and generate `call` / `call_method` instructions (omitting temp assignment when the callee returns `Void`).

### Trace Mode and Week 6 Testing
Every AST reduction appends a `TraceStep` recording the step number, source location, production rule, synthesized `.place`/`.labels`, semantic action, and newly emitted instructions. `src/week06_demo.py` exposes the `week6` CLI command (with `--trace` and `--code-only`), exercised against `samples/valid/week06_sdt.zara` and verified by `tests/test_sdt.py`.
