# Zara Programming Language Compiler - Technical Report

This report tracks the design and implementation of each compiler phase across Weeks 1 to 11.

---

## 1. Architecture Overview

The compiler is structured as Python modules under `src/`:
- Language spec: [docs/zara-spec.md](./zara-spec.md)
- Symbol table (`src/symbol_table.py`): scoped symbol storage used by the Week 1 demo and the front-end parsers
- Lexer (`src/lexer.py`): regex-based scanner converting `.zara` source text into positioned tokens
- Top-down parser (`src/parser.py`): recursive descent parser converting tokens into an AST and populating scopes in `SymbolTable`
- Bottom-up parser (`src/bottom_up_parser.py`): shift-reduce (LR) parser producing matching AST nodes, `SymbolTable` entries, and step-by-step parse traces
- Semantic analyzer (`src/semantic_analyzer.py`): scoped type checker validating declarations, expressions, subprograms, classes, arrays, and stacks
- Syntax-directed translator (`src/sdt.py`): post-order attribute evaluator computing synthesized `.place`, `.code`, and control-flow labels
- TAC intermediate representation (`src/tac_ir.py`, `src/tac_verifier.py`, `src/tac.py`): quadruple-based Three-Address Code models, generator, and jump-target verifier
- Basic blocks and code optimizer (`src/cfg.py`, `src/optimizer.py`): CFG construction, natural loop detection, constant folding, dead code elimination, LICM, and unified before/after diffs
- Upcoming phases: OOP extensions (Week 9), target assembly codegen (Week 10), and error recovery (Week 11)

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

## 5. Week 4: Syntax Analysis – Bottom-Up Parsing

### Shift-Reduce Parsing and Trace Output
`src/bottom_up_parser.py` implements `ShiftReduceParser`, a bottom-up shift-reduce (LR) parser over `Token` streams from `src/lexer.py` that builds the same AST hierarchy (`Program`, `VarDecl`, `FunctionDecl`, `ClassDecl`, `MethodDecl`, `IfStmt`, `ForStmt`, `DoWhileStmt`, `WhileStmt`, expressions) and `SymbolTable` entries as the Week 3 top-down parser. Every step is recorded as a `TraceStep(step, action, stack, lookahead, production)` with `SHIFT`, `REDUCE`, `ACCEPT`, and `ERROR` transitions formatted by `format_trace()`.

### Conflict Resolution Strategy
Shift/reduce and context conflicts are resolved explicitly in `_should_reduce` and `_find_reduction`:
- **Operator precedence & associativity:** Postfix (`()`, `[]`, `.`) > unary (`-`) > multiplicative (`*`, `/`) > subtractive (`-`) > relational (`>`) > equality (`==`) > assignment (`=`). Left-associative binary levels reduce before shifting equal/lower-precedence lookaheads, while assignment (`=`) shifts on `=` for right-associativity and validates l-value targets.
- **Dangling `else`:** When the stack ends with `IF LPAREN Expr RPAREN Stmt` and lookahead is `ELSE`, `SHIFT` wins over `REDUCE` so `else` binds to the nearest inner `if`.
- **Unary vs binary `-`:** `UnaryExpr -> MINUS UnaryExpr` reduces only when the symbol beneath `MINUS` is not `SubExpr`.
- **Declarations, calls, and containers:** `TypeSpec IDENTIFIER` shifts `[` or `=` before reducing `VarDeclCore`, `>` closes `Array<T>`/`Stack<T>` rather than triggering relational reduction, and `ClassMember`/`Stmt`/`TopItem` reductions are gated by class-body and block/top-level context.

### Error Recovery and Week 4 Testing
On invalid shifts or unexpected `EOF`, `ShiftReduceParser` logs `SyntaxErrorItem` coordinates and synchronizes via panic-mode stack unwinding and token skipping to `;` or statement/declaration starters. Unit and AST/symbol-table equivalence tests live in `tests/test_bottom_up_parser.py` against `samples/valid/week04_bottom_up.zara`, `samples/invalid/week04_bottom_up_errors.zara`, and all Week 1–3 samples.

---

## 6. Week 5: Semantic Analysis

### Type Model and Scoped Environment
`src/semantic_analyzer.py` walks the AST produced by either parser and builds a lexically scoped type environment. `SemanticType` represents built-in, class, and container types (`Integer`, `Float`, `String`, `Void`, `Boolean` for comparison results, `Array<T>`, `Stack<T>`, and user classes), while `SemanticSymbol` records each declaration's kind, type, scope, depth, parameters, and return type.
- Scopes are opened for the global level, each class, each function or method, each block, and each `for` header. Lookups walk outward and fall back to inherited class members.
- Declaration collection happens in two passes so classes, functions, and globals can be referenced before they appear in source order.

### Type Checking and Program Validation
- **Declarations:** duplicate symbols in the same scope, unknown types, `Void` variables, `Void` container elements, and duplicate parameters are rejected, while shadowing an outer scope is allowed.
- **Expressions:** literals, identifiers, `this`/`super`, unary minus, binary arithmetic (`-`, `*`, `/` with `Integer`→`Float` promotion), comparisons (`==`, `>` producing `Boolean`), assignment, calls, indexing, member access, `new`, and array literals are all typed.
- **Subprograms and methods:** argument counts and argument types are checked against each signature, return statements must match the declared return type, `Void` functions cannot return values, non-`Void` functions must return on all paths, and functions/methods cannot be used as values.
- **Classes:** superclasses must exist, inheritance cycles are rejected, `this` and `super` are only valid inside class context, and member access is resolved across the inheritance chain with subclass-to-superclass assignment allowed.
- **Arrays and stacks:** array sizes must be `Integer`, indices must be `Integer`, array literals must have a consistent element type, indexing yields the element type, and stack `push`/`pop`/`peek`/`isEmpty` enforce the declared element type.

### Error Recovery and Week 5 Testing
Every check records a `SemanticErrorItem` with line/column coordinates and the offending source line instead of stopping at the first problem, so one pass reports multiple errors. `analyze_source()` and `SemanticAnalyzer.analyze()` raise `SemanticError` unless `raise_on_error=False`. Tests in `tests/test_semantic_analyzer.py` cover valid Week 1–5 samples, the `week5` CLI/demo, duplicate and undeclared symbols, type mismatches, argument and return validation, array/stack consistency, class inheritance, and the multi-error `samples/invalid/week05_semantic_errors.zara`.

---

## 7. Week 6: Syntax-Directed Translation (SDT)

### Synthesized Attributes and Translation Rules
`src/sdt.py` defines `SDTAttributes(place, code, labels, data_type, rule)` and `SyntaxDirectedTranslator`, which evaluates the AST bottom-up (post-order) to synthesize intermediate instructions:
- **Expressions (`LiteralExpr`, `IdentifierExpr`, `UnaryExpr`, `BinaryExpr`, `AssignExpr`, `IndexExpr`, `MemberExpr`, `ArrayLiteral`, `NewExpr`)**: Primary nodes synthesize their `.place` directly without emitting instructions; composite expressions allocate fresh temporaries (`t0`, `t1`, ...) and synthesize `.code` by concatenating child `.code` sequences with the new instruction. Array stores (`scores[i] = ...`) and member stores (`this.mark = ...`) evaluate index/object subexpressions without emitting spurious reads.
- **Control Flow & Loops (`IfStmt`, `WhileStmt`, `DoWhileStmt`, `ForStmt`)**: Control constructs synthesize fresh labels (`L0`, `L1`, ...) mapped by role (`begin`, `cond`, `false`, `next`) and emit conditional/unconditional jumps (`ifFalse ... goto`, `if ... goto`, `goto`) around translated child blocks.
- **Subprograms & Calls (`FunctionDecl`, `MethodDecl`, `ReturnStmt`, `CallExpr`)**: Subprograms emit entry/exit labels (`func_<name>:`, `end_func_<name>:`) and `receive` parameter bindings; `Void` functions automatically ensure a trailing `return`. Call sites evaluate all arguments first, emit `param` directives, and generate `call` / `call_method` instructions (omitting temp assignment when the callee returns `Void`).

### Trace Mode and Week 6 Testing
Every AST reduction appends a `TraceStep` recording the step number, source location, production rule, synthesized `.place`/`.labels`, semantic action, and newly emitted instructions. `src/week06_demo.py` exposes the `week6` CLI command (with `--trace` and `--code-only`), exercised against `samples/valid/week06_sdt.zara` and verified by `tests/test_sdt.py`.

---

## 8. Week 7: Intermediate Representation (Three-Address Code)

### Quadruple Model and Lowering Rules
`src/tac_ir.py` defines `TACOp`, `TACInstruction(op, arg1, arg2, result, data_type, line, column)`, `TACSubprogram`, `TACProgram`, and formatters; `src/tac.py` implements `TACGenerator`, lowering Zara ASTs (alongside symbol table and semantic analysis type information) into linear, typed Three-Address Code:
- **Arithmetic, Unary, and Comparisons:** Binary (`*`, `/`, `-`, `>`, `==`) and unary (`uminus`) expressions allocate fresh temporaries (`t0`, `t1`, ...) with inferred result types (`Integer`, `Float`, `Boolean`); chained assignments evaluate right-to-left and shadowed inner-block locals within a subprogram are disambiguated (`name$1`).
- **Control Flow:** `if-else`, `while`, `do-while`, and `for` statements lower to `label`, `ifFalse`, `if`, and `goto` instructions using sequential labels (`L0`, `L1`, ...).
- **Subprograms, Classes, and Containers:** Functions and methods emit `func_begin`/`func_end` boundaries with `receive` bindings and ensure trailing `return` on `Void` bodies. Calls emit `param` directives before `call` / `call_method` (including implicit `this.` method calls inside classes). Arrays lower to `alloc_array`, `arr_load`, and `arr_store`; `Stack<T>` declarations and operations lower explicitly to `alloc_stack`, `stack_push`, `stack_pop`, `stack_peek`, and `stack_empty`; object allocations and field accesses lower to `new`, `member_load`, and `member_store`.

### TAC Verification and Week 7 Testing
`verify_tac()` in `src/tac_verifier.py` validates the generated TAC stream by checking label uniqueness, verifying that every `goto`/`ifFalse`/`if` resolves to a defined label within the same subprogram scope, enforcing operand discipline, and matching `param` counts against `call`/`call_method`/`new` arities. `src/week07_demo.py` provides the `week7` CLI command (with `--quads` and `--tac-only`), exercised on `samples/valid/week07_tac.zara` and tested in `tests/test_tac.py` alongside all valid and invalid sample programs.

---

## 9. Week 8: Code Optimization

### Basic Blocks, CFG, and Natural Loops
`src/cfg.py` partitions the Week 7 TAC stream into maximal straight-line `BasicBlock` nodes per scope (`global`, `class:<Name>`, or subprogram `func_*`/`method_*`) using standard leader identification (scope starts, label definitions/jump targets, and instructions following jumps, `return`, `func_end`, or `class_end`). It links fallthrough and branch edges, computes per-scope dominator sets via iterative dataflow, identifies back edges (`latch -> header` where `header` dominates `latch`), and extracts `NaturalLoop` bodies ordered innermost-first.

### Optimization Passes and Fixed-Point Driver
`optimize_tac()` in `src/optimizer.py` runs three passes to a fixed point (up to 10 iterations) and re-verifies the result with `verify_tac()`:
- **Constant Folding (`_run_constant_folding`):** Evaluates compile-time `*`, `/`, `-`, unary `-`, `>`, and `==` operations (including string equality and C/Java-style truncating integer division while preserving division by zero). Intra-block constant propagation enables chained expression folding and constant branch simplification (`ifFalse`/`if` folded to `goto` or removed), while invalidating globals across calls and resetting at block boundaries.
- **Dead Code Elimination (`_eliminate_unreachable_code`, `_eliminate_dead_assignments`, `_remove_redundant_jumps_and_labels`):** Drops unreachable CFG blocks and instructions after `goto`/`return`, performs backward liveness analysis per subprogram to eliminate dead pure scalar assignments (preserving globals, parameters, and side-effectful container/call ops), removes unused local `declare` instructions, and cleans up fallthrough `goto`s and unreferenced auto-labels (`L0`, `L1`, ...).
- **Loop-Invariant Code Motion (`_run_licm`):** Iteratively identifies pure scalar instructions (excluding unsafe non-constant divisions, globals, and multi-def variables) whose operands are invariant inside a natural loop and hoists them—along with matching local `declare` instructions—to a loop preheader, creating a fresh preheader label and redirecting external jumps when the header has multiple external predecessors.

### Diff View and Week 8 Testing
`OptimizedTACProgram` exposes `format_diff()` (unified before/after TAC diff via `difflib`), `format_blocks()`, `format_changes()`, `format_stats()`, and `format_verification()`. `src/week08_demo.py` wires the `week8` CLI command (`--blocks`, `--no-diff`, `--no-changes`, `--opt-only`), exercised on `samples/valid/week08_optimization.zara`. Tests in `tests/test_optimizer.py` cover CFG/loop detection, constant folding, DCE, LICM (nested loops, preheaders, unsafe divisions), runtime semantic equivalence via a TAC interpreter, all valid Week 1–8 samples, and CLI modes.

---

## 10. Week 10: Machine Code Generation (`ZaraASM`)

### Modular Codegen Architecture
To keep the backend easy to read and maintain, Week 10 is split across four small modules:
- **`src/zara_asm.py`:** Defines `AsmInstruction`, `ClassLayout`, `FrameLayout`, `AsmProgram`, and literal/formatting helpers (`format_asm()`, `format_layouts()`, `stats()`).
- **`src/asm_layout.py`:** Extracts inherited class field byte offsets (8-byte word slots, parent fields placed first so subclass references remain offset-compatible), resolved method dispatch tables (vtables), global variable declarations, interned string literals (`.data` / `.str`), and per-subprogram stack frame maps (`[FP+16]` onward for arguments, `[FP-8]` downward for locals and temporaries).
- **`src/codegen.py`:** Implements `ZaraCodeGenerator`, lowering either raw Week 7 TAC or Week 8 optimized TAC into register-based `ZaraASM`:
  - **Calling Convention:** Arguments are pushed right-to-left; methods push the implicit `this` pointer last so it sits at `[FP+16]` (explicit args start at `[FP+24]`). Return values travel in `R0`, and callers reclaim argument slots with `ADD SP, SP, <bytes>`.
  - **Arithmetic, Control Flow, and Containers:** `*`, `/`, `-`, and unary `-` emit `MUL`, `DIV`, `SUB`, and `NEG`. Relational/equality checks (`>`, `==`) emit `CMP` with `JG`/`JEQ`/`JMP`, and branches emit `CMP`/`JEQ`/`JNE`/`JMP`. Arrays and stacks lower to `ALLOC_ARRAY`, indexed `LOAD`/`STORE`, `ALLOC_STACK`, and `STACK_PUSH`/`POP`/`PEEK`/`EMPTY`.
  - **OOP Lowering:** `new` emits `ALLOC_OBJ` with resolved object byte size; member accesses use resolved `ClassLayout` offsets (`[R1+<offset>]`); method calls push the receiver and emit `CALL_VIRTUAL <method>` for dynamic dispatch through the object's class vtable (while `super.<method>()` resolves statically with `CALL`).
- **`src/zara_vm.py`:** A lightweight register/stack/heap VM that executes generated `ZaraASM` programs directly to verify runtime semantics (including recursion, containers, inheritance, and polymorphic method dispatch).

### Week 10 Demo and Verification
`src/week10_demo.py` wires the `week10` CLI subcommand (`--optimize`, `--layouts`, `--run`, `--out`) into `src/main.py` and exercises `samples/valid/week10_codegen.zara`. Tests in `tests/test_codegen.py` verify arithmetic precedence, control flow, recursive stack frames, arrays/stacks, inheritance layouts and virtual dispatch, raw-vs-optimized runtime equivalence (`Return value (R0): 96`, 490 vs 484 VM steps), compilation of all valid Week 1–10 samples, and CLI modes.
