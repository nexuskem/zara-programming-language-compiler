# Zara Programming Language Compiler - Project Plan

Course: CCS 3207 Compiler Construction (B.Sc. Computer Science, Year 3)
Project: Design and Implementation of the Zara Programming Language Compiler
Duration: 11 Weeks
Group Size: 5 Students
Reference: [zara project.pdf](./zara%20project.pdf)

---

## 1. Language Requirements

From [zara project.pdf](./zara%20project.pdf), our Zara compiler needs to support:

- Data types: `Integer`, `Float`, `String`, `Array`, `Stack`
- Operators: `=`, `*`, `/`, `-`, `>`, `==`
- Control flow: `if-else`, `do-while`, `for`
- Subprograms: functions and methods
- OOP: classes, objects, and inheritance

---

## 2. Initial Setup & Decisions (Before Week 1)

### Group & GitHub Checklist
1. List all 5 members with registration numbers and assign a group leader to coordinate check-ins and reviews.
2. Confirm the GitHub repo name matches `Zara-Compiler-2026-GroupX` (using our assigned group number instead of `zara-programming-language-compiler` if required).
3. Add all 5 members plus the lecturer and course tutor as GitHub collaborators.
4. Keep `README.md` updated with member names, registration numbers, roles, setup steps, and usage instructions.

### Git Workflow
- Keep `main` working at all times and do weekly work on feature branches (for example `week01/symbol-table`, `week02/lexer`, `week03/top-down-parser`).
- Merge work through pull requests reviewed by another group member so everyone's commits and PRs show up clearly on GitHub.
- Write a short weekly progress file under `docs/weekly-updates/` at the end of each week.
- Share coding, testing, documentation, and demo prep across all 5 members.

### Design Choices
- Implementation language: Python 3 (`unittest` / `pytest` for tests, standard library only so setup stays simple).
- Concrete syntax: C/Java-style syntax (`;` at the end of statements and `{ }` for blocks), documented in `docs/zara-spec.md`.
- Operator precedence: `*` and `/` highest, then `-`, then `>`, then `==`, and `=` lowest.
- Target output for Week 10: a simple register-based educational assembly (`ZaraASM`) so Week 7 three-address code maps to it cleanly.

### Planned Folder Structure
```text
.
├── README.md                    # Group info, setup, and run instructions
├── PLAN.md                      # 11-week plan
├── docs/
│   ├── zara-spec.md             # Zara syntax and grammar notes
│   ├── technical-report.md      # Architecture and phase write-ups
│   ├── contribution-report.md   # Who did what each week
│   └── weekly-updates/          # Weekly logs (week-01.md .. week-11.md)
├── src/                         # Compiler modules (symbol_table, lexer, parser, semantic, ir, opt, codegen, errors)
├── samples/
│   ├── valid/                   # Working .zara test programs
│   └── invalid/                 # Failing .zara programs for error tests
└── tests/                       # Unit and integration tests
```

---

## 3. Weekly Plan (Weeks 1 to 11)

For each week, we will follow the same cycle: agree on the input/output format, split the work across branches, write the code and `.zara` test files, run tests, open PRs, and update the docs.

### Week 1: Overview of Compilers and Symbol Table
Goal: Build a symbol table supporting `Integer`, `Float`, `String`, `Array`, and `Stack`, with add, update, search, and retrieve operations. Demonstrate it on a Zara program with variables and subprograms.

Steps:
1. Write down the concrete Zara syntax in `docs/zara-spec.md` and set up `src/` and `tests/`.
2. Create the symbol entry structure (name, kind, data type, element type/size for arrays and stacks, scope name/depth, value, line number).
3. Implement `SymbolTable` with `add`, `update`, `search`, `retrieve`, and nested scopes for functions and blocks.
4. Write `samples/valid/week01_symbols.zara` with all 5 data types and subprograms, plus a quick Week 1 loader script to populate and print the table.
5. Add unit tests for duplicates, missing symbols, updates, and shadowing.

Done when: All 5 types and subprograms work in tests and the Week 1 demo prints the symbol table accurately for the sample `.zara` file.

---

### Week 2: Lexical Analysis
Goal: Build a regex-based lexer that identifies keywords, operators, data types, identifiers, and literals, and reports lexical errors.

Steps:
1. List all token types in `docs/zara-spec.md` (keywords, type names, operators, punctuation, identifiers, int/float/string literals).
2. Order regex patterns properly (longest match first, e.g., `==` before `=`, floats before ints, keywords before identifiers, skipping comments and whitespace).
3. Build `Token` (type, lexeme, line, column) and `Lexer`.
4. Detect bad characters, malformed numbers, and unclosed strings with line and column numbers.
5. Test with valid and lexically invalid `.zara` sample files.

Done when: The lexer tokenizes valid Zara programs accurately and flags bad tokens with locations.

---

### Week 3: Syntax Analysis - Top-Down Parsing
Goal: Implement a recursive descent parser for expressions, `if-else`, `for`, `do-while`, and subprograms.

Steps:
1. Write out the Zara grammar in `docs/zara-spec.md`, removing left recursion and left-factoring where needed for recursive descent.
2. Define AST node classes for declarations, expressions, statements, loops, and functions.
3. Implement recursive descent methods following the operator precedence table.
4. Hook the parser up to the Week 2 lexer and Week 1 symbol table.
5. Test with valid and invalid `.zara` programs (nested loops, missing semicolons, bad expressions).

Done when: Valid programs produce clean ASTs and syntax errors are caught with clear messages.

---

### Week 4: Syntax Analysis - Bottom-Up Parsing
Goal: Build a bottom-up parser (Shift-Reduce / LR) for arithmetic expressions, conditionals, and loops, showing parse steps and explaining conflicts.

Steps:
1. Define the grammar subset for expressions, `if-else`, `do-while`, and `for`.
2. Build the `ACTION` / `GOTO` tables (or shift-reduce state driver) and stack trace output.
3. Print each `SHIFT`, `REDUCE`, and `ACCEPT` step along with stack and remaining tokens.
4. Document any shift-reduce or reduce-reduce conflicts (like dangling `else` and operator precedence) and how we resolved them in `docs/technical-report.md`.
5. Test expressions, conditionals, and loops and check the parse traces.

Done when: Target constructs parse cleanly, trace output is readable, and conflict resolution is written up.

---

### Week 5: Semantic Analysis
Goal: Implement type checking, scope management, function/method validation, and array/stack type consistency.

Steps:
1. Extend the Week 1 symbol table into a full scope stack covering global, class, subprogram, and block scopes.
2. Walk the AST to check:
   - undeclared variables and duplicate declarations in the same scope
   - type rules for `*`, `/`, `-`, `>`, `==`, assignments, and loop/if conditions
   - function and method argument counts, argument types, and return types
   - array index types and element type matching for `Array` and `Stack` operations
3. Add valid and invalid `.zara` test programs covering each check.

Done when: Valid programs pass semantic checks and invalid semantic cases produce accurate errors.

---

### Week 6: Syntax-Directed Translation
Goal: Implement syntax-directed translation (SDT) rules with synthesized attributes for expressions, loops, and subprograms.

Steps:
1. Write out the SDT attribute rules (`.place`, `.code`, labels) in `docs/zara-spec.md`.
2. Implement synthesized attribute evaluation for expressions, `if-else`, `do-while`, `for`, and subprograms.
3. Add a trace mode that prints attribute values and emitted intermediate instructions step by step.
4. Test on sample programs and include attribute tables in `docs/technical-report.md`.

Done when: Expressions, loops, and subprograms translate via synthesized attributes with clear trace output.

---

### Week 7: Intermediate Representation
Goal: Build a Three-Address Code (TAC) generator for arithmetic, control structures, and method calls.

Steps:
1. Define our TAC instruction format (`t1 = a * b`, `x = t1`, `ifFalse t1 goto L1`, `goto L2`, `L1:`, `param x`, `t2 = call f, n`, `return`).
2. Add temporary (`t0, t1, ...`) and label (`L0, L1, ...`) generators.
3. Generate TAC for arithmetic/comparisons, `if-else`, `do-while`, `for`, function/method calls, and array/stack access.
4. Test generated TAC across sample programs and verify jump targets and temporaries.

Done when: Complete Zara programs lower cleanly into valid TAC instructions.

---

### Week 8: Code Optimization
Goal: Implement constant folding, dead code elimination, and loop-invariant code motion, and compare before vs. after TAC.

Steps:
1. Split Week 7 TAC into basic blocks and build a simple control-flow graph / loop detector.
2. Implement constant folding (evaluating constant operations at compile time).
3. Implement dead code elimination (dropping unreachable blocks and unused assignments).
4. Implement loop-invariant code motion (moving loop-invariant computations before the loop).
5. Add a comparison mode showing TAC before and after optimization along with instruction counts.

Done when: All three passes work on Week 7 TAC and show measurable before/after reductions on test cases.

---

### Week 9: Object-Oriented Code
Goal: Extend the compiler for classes, inheritance, objects, and methods, and demonstrate hierarchies plus inheritance/overloading.

Steps:
1. Add `class`, `extends`, `new`, `this`, `super`, and `method` support across the lexer, parser, symbol table, semantic checks, and TAC generator.
2. Handle field layouts (including inherited fields), inheritance cycle detection, and method dispatch/overloading.
3. Write valid and invalid OOP `.zara` programs (class hierarchies, object creation, method calls, missing base class, bad method calls).

Done when: Classes, inheritance, object instantiation, and method calls work end to end.

---

### Week 10: Machine Code Generation
Goal: Generate low-level assembly/machine instructions for arithmetic, control flow, method calls, and object creation.

Steps:
1. Map TAC instructions to `ZaraASM` (registers, stack frames, calling convention, labels, object allocation/offsets).
2. Lower arithmetic/comparison ops, conditional/loop jumps, function/method calls, and object/array/stack operations.
3. Run end-to-end tests from `.zara` source to assembly output and check the generated instructions.

Done when: Full Zara programs compile into valid target assembly instructions.

---

### Week 11: Error Handling and Recovery
Goal: Add lexical, syntax, and semantic error messages with recovery so the integrated compiler handles faulty inputs gracefully.

Steps:
1. Use one shared diagnostic format across all phases (phase name, line, column, message, code line).
2. Implement recovery in each front-end phase:
   - Lexer: skip bad characters and keep scanning.
   - Parser: panic-mode sync on `;`, `}`, or statement keywords so parsing continues after an error.
   - Semantic analyzer: assign an error sentinel type to avoid noisy follow-up errors.
3. Test with combined error programs (`samples/invalid/week11_all_errors.zara`) and run the full regression suite before submission.

Done when: The integrated compiler reports multiple lexical, syntax, and semantic errors cleanly and all tests pass.

---

## 4. Weekly Member Assignments

Fill in names and assign who leads implementation, writes tests, and handles docs/review each week:

| Week | Member 1 (Leader) | Member 2 | Member 3 | Member 4 | Member 5 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Week 1: Symbol Table & Spec | | | | | |
| Week 2: Lexical Analysis | | | | | |
| Week 3: Top-Down Parser | | | | | |
| Week 4: Bottom-Up Parser | | | | | |
| Week 5: Semantic Analysis | | | | | |
| Week 6: Syntax-Directed Translation | | | | | |
| Week 7: TAC Generation | | | | | |
| Week 8: Code Optimization | | | | | |
| Week 9: Object-Oriented Support | | | | | |
| Week 10: Machine Code Gen | | | | | |
| Week 11: Error Recovery & Integration | | | | | |

---

## 5. Final Submission & Video Plan (End of Week 11)

### Submission Checklist
1. GitHub repository link (`Zara-Compiler-2026-GroupX`, all 5 members + lecturer + tutor added, visible commits/PRs).
2. YouTube video link (max 15 minutes, all 5 members speaking).
3. `README.md` with members, reg numbers, roles, install/run instructions, and supported features.
4. Technical report (`docs/technical-report.md` / PDF).
5. Sample `.zara` programs (working demos and error test files).
6. Group contribution report (`docs/contribution-report.md` / PDF).

### 15-Minute Video Breakdown
Aim for ~14 minutes total so we stay comfortably under the 15-minute limit:

| Time | Section | Presenter(s) | What to Show |
| :--- | :--- | :--- | :--- |
| 0:00 - 1:00 | 1. Group Introduction | Leader + all 5 | Project overview and quick intro of all 5 members |
| 1:00 - 2:30 | 2. Compiler Architecture | Member 1 / 2 | Pipeline from `.zara` source down to target code |
| 2:30 - 7:00 | 3. Implementation Walkthrough | All 5 split | Symbol table, lexer, top-down & bottom-up parsers, semantics, SDT/TAC, optimization, OOP, codegen |
| 7:00 - 10:30 | 4. Live Demo | Member 3 / 4 | Run valid `.zara` files (types, loops, OOP, TAC optimization, assembly output) |
| 10:30 - 12:30 | 5. Error Handling Demo | Member 5 | Run invalid `.zara` files showing lexical, syntax, and semantic errors |
| 12:30 - 13:30 | 6. GitHub Tour | Group Leader | Repo structure, branches, PRs, and contributor history |
| 13:30 - 14:30 | 7. Conclusion | Assigned member(s) | Summary, challenges we ran into, and lessons learned |

Before recording: do a timed dry run, bump terminal font size so text is easy to read, and double-check audio for everyone.
