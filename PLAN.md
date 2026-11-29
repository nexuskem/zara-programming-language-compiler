# Zara Programming Language Compiler — Project Execution Plan

**Course:** CCS 3207 Compiler Construction (B.Sc. Computer Science, Year 3)  
**Project Title:** Design and Implementation of the Zara Programming Language Compiler  
**Duration:** 11 Weeks  
**Group Size:** 5 Students  
**Specification Source:** [zara project.pdf](./zara%20project.pdf)

> **Academic Integrity Notice:** Per [zara project.pdf](./zara%20project.pdf), students are prohibited from using generative AI tools to produce assignment solutions unless explicitly authorized by the lecturer. This document is strictly an engineering roadmap and coordination checklist—all language specifications, compiler implementations, grammars, tests, reports, and sample programs must be authored independently by the group.

---

## 1. Required Zara Language Scope

Every phase of our compiler must align with the core Zara specification defined in [zara project.pdf](./zara%20project.pdf):

- **Data Types:** `Integer`, `Float`, `String`, `Array`, `Stack`
- **Operators:** Assignment (`=`), Multiplication (`*`), Division (`/`), Subtraction (`-`), Greater Than (`>`), Equality (`==`)
- **Control Structures:** `if-else`, `do-while`, and `for` loops
- **Subprograms:** Functions and methods
- **Object-Oriented Features:** Classes, objects, and inheritance

---

## 2. Phase 0 — Group Setup, GitHub Workflow & Upfront Decisions (Before Week 1)

Before writing Week 1 code, the group will complete the administrative and architectural groundwork required by the project brief.

### 2.1 Group & Repository Checklist
1. **Confirm 5 Members & Group Leader:** Record all 5 full names and registration numbers, and appoint 1 Group Leader to coordinate weekly check-ins, PR reviews, and progress reporting.
2. **Verify Repository Naming:** The project brief requires the GitHub repository to be named `Zara-Compiler-2026-GroupX` (where `X` is our assigned group number). Confirm whether this repository (`zara-programming-language-compiler`) should be renamed on GitHub to `Zara-Compiler-2026-GroupX` once the group number is assigned.
3. **Add All Collaborators:**
   - Invite all 5 group members to the repository.
   - Invite both the **lecturer** and the **course tutor** as GitHub collaborators for monitoring and assessment.
4. **Update `README.md`:** List all 5 members, their registration numbers, and their assigned responsibilities (and maintain it as project documentation grows).

### 2.2 GitHub Collaboration & Contribution Standards
To ensure every member's work is clearly visible through commits, branches, and pull requests across all 11 weeks:
- **Branching Strategy:** Keep `main` protected/stable. Create weekly feature branches per task (e.g., `week01/symbol-table`, `week02/lexer-literals`, `week03/rd-parser-loops`).
- **Pull Requests & Reviews:** Every weekly deliverable is merged via Pull Request with at least one peer review from another group member. Avoid committing directly to `main` for feature code.
- **Weekly Progress Updates:** At the end of each week, add a brief weekly progress log (e.g., `docs/weekly-updates/week-XX.md`) summarizing what was completed, PRs merged, blockers, and individual contributions.
- **Balanced Workload Rotation:** Rotate responsibilities across coding, test authoring, documentation, and demo preparation so all 5 members have meaningful contributions in every category.

### 2.3 Upfront Technical Decisions (Group Design Workshop)
Because [zara project.pdf](./zara%20project.pdf) specifies high-level features rather than concrete syntax or tooling, the group should agree on and document the following in `docs/zara-spec.md` during Week 1:
1. **Implementation Language & Tooling:** Choose one implementation language for the compiler (e.g., Python, Java, C++, etc.), a testing framework, and CLI entry-point conventions.
2. **Concrete Zara Syntax:** Define exact keywords, comment syntax, statement terminators (`;` or newlines), block delimiters (`{}` or indentation), variable declaration syntax, `Array` indexing/declaration syntax, `Stack` operations (`push`, `pop`, `peek`, `isEmpty`, etc.), function/method declarations, and `class`/inheritance/object instantiation syntax.
3. **Operator Semantics & Precedence:** Document precedence and associativity for `=`, `*`, `/`, `-`, `>`, `==` (and decide whether auxiliary operators such as `+`, `<`, or logical operators are needed by sample programs, while keeping all required operators first-class).
4. **Target Assembly / Machine Model (for Week 10):** Agree early on the target low-level representation (e.g., a documented educational assembly subset, RISC-V/x86-64 subset, or custom stack/register VM assembly) so TAC design in Week 7 maps cleanly in Week 10.

### 2.4 Proposed Repository Layout
```text
.
├── README.md                    # Group members, reg numbers, roles, setup & usage guide
├── PLAN.md                      # This execution plan
├── docs/
│   ├── zara-spec.md             # Group-authored Zara language specification & grammar
│   ├── technical-report.md      # Cumulative report updated after each phase
│   ├── contribution-report.md   # Running log of each member's commits/PRs/tasks
│   └── weekly-updates/          # Weekly GitHub progress logs (week-01.md .. week-11.md)
├── src/                         # Compiler modules (symbol_table, lexer, parser, semantic, ir, opt, codegen, errors)
├── samples/
│   ├── valid/                   # Valid .zara programs per feature/week
│   └── invalid/                 # Invalid .zara programs for lexical/syntax/semantic error testing
└── tests/                       # Automated unit & integration tests per phase
```

---

## 3. Week-by-Week Execution Plan (Weeks 1–11)

Each week follows a consistent 5-step execution rhythm:
1. **Spec & Design Review** — Confirm grammar/data-structure contracts for the week's phase.
2. **Task Split & Branching** — Divide sub-components among the 5 members on feature branches.
3. **Implementation & Integration** — Build the week's module and connect it to previous phases.
4. **Sample Programs & Testing** — Write valid and invalid `.zara` test programs plus automated tests.
5. **PR Merge, Docs & Weekly Update** — Merge PRs, update `docs/technical-report.md` and `docs/contribution-report.md`, and post the weekly GitHub update.

---

### Week 1: Overview of Compilers and Symbol Table
- **Syllabus Requirement:** Implement a basic symbol table for Zara supporting `Integer`, `Float`, `String`, `Array`, and `Stack` data types, with operations for adding, updating, searching, and retrieving symbols. Write a Zara program containing variable declarations and subprograms, and demonstrate symbol table accuracy.
- **How We Will Execute It:**
  1. Finalize `docs/zara-spec.md` (Phase 0 workshop) and initialize `src/` and `tests/` scaffolding.
  2. Define the symbol entry schema (name, category/kind such as variable/array/stack/subprogram/parameter, data type, scope level, value/metadata, and source location).
  3. Implement the symbol table data structure supporting `insert`/`add`, `update`, `search`/`lookup`, and `retrieve`, plus basic scope nesting for subprograms.
  4. Write a sample Zara program in `samples/valid/week01_symbols.zara` exercising all 5 data types and subprogram declarations, and build a driver/CLI script that populates and prints/verifies the symbol table.
  5. Add unit tests covering duplicate declarations, missing symbols, updates, and scope lookups.
- **Definition of Done:** Symbol table passes unit tests for all 5 types + subprograms; sample `.zara` program runs and prints accurate symbol table state; PRs merged and Week 1 update posted.

---

### Week 2: Lexical Analysis
- **Syllabus Requirement:** Develop a lexical analyzer for Zara using regular expressions to identify keywords, operators, data types, identifiers, and literals. Test with sample Zara programs demonstrating token recognition and lexical error detection.
- **How We Will Execute It:**
  1. List every Zara token class in `docs/zara-spec.md`: keywords (`if`, `else`, `do`, `while`, `for`, `class`, etc.), data type names (`Integer`, `Float`, `String`, `Array`, `Stack`), operators (`=`, `*`, `/`, `-`, `>`, `==`), delimiters, identifiers, and literals (integer, float, string).
  2. Define regular-expression rules in longest-match and priority order (e.g., matching `==` before `=`, keywords before identifiers, floats before integers, whitespace/comments skipping).
  3. Implement the `Token` representation (type, lexeme, line, column) and regex-based `Lexer`.
  4. Handle lexical error detection (unterminated strings, invalid characters, malformed numeric literals) with line/column reporting.
  5. Write valid programs (`samples/valid/week02_tokens.zara`) and lexically invalid programs (`samples/invalid/week02_lexical_errors.zara`) and verify token streams via automated tests.
- **Definition of Done:** Lexer accurately tokenizes all Zara constructs, detects and reports lexical errors with positions, and passes tests on valid and invalid `.zara` samples.

---

### Week 3: Syntax Analysis — Top-Down Parsing
- **Syllabus Requirement:** Implement a recursive descent parser for Zara recognizing expressions, conditional statements (`if-else`), `for` loops, `do-while` loops, and subprograms. Test with valid and invalid Zara programs.
- **How We Will Execute It:**
  1. Write the context-free grammar (CFG) for Zara in `docs/zara-spec.md`, factoring out left recursion and applying left factoring so it is suitable for LL(1)/recursive descent parsing.
  2. Define AST node structures for program, declarations, expressions, `if-else`, `do-while`, `for`, and subprogram definitions/calls.
  3. Implement recursive descent parsing methods corresponding to each non-terminal, enforcing operator precedence (`*`, `/` > `-` > `>`, `==` > `=`).
  4. Integrate the parser with the Week 2 lexer and Week 1 symbol table hooks (where applicable for declarations).
  5. Create valid and invalid `.zara` programs testing nested conditionals, loops, malformed expressions, and missing delimiters.
- **Definition of Done:** Recursive descent parser builds ASTs for all required constructs on valid inputs and rejects invalid syntax cleanly with location info.

---

### Week 4: Syntax Analysis — Bottom-Up Parsing
- **Syllabus Requirement:** Develop a bottom-up parser using Shift-Reduce or LR parsing techniques supporting arithmetic expressions, conditionals, and loops. Demonstrate parsing operations, identify parsing conflicts, and explain how ambiguities are resolved.
- **How We Will Execute It:**
  1. Construct the LR/shift-reduce grammar subset covering arithmetic expressions, `if-else` conditionals, and `do-while` / `for` loops.
  2. Design or generate the LR parsing tables (`ACTION` and `GOTO` tables, or explicit shift/reduce state machine + parsing stack).
  3. Implement the shift-reduce driver with a tracing mode that prints step-by-step stack contents, remaining input, and `SHIFT` / `REDUCE` / `ACCEPT` / `ERROR` actions for demonstration.
  4. Explicitly document encountered shift-reduce and reduce-reduce conflicts (such as dangling `else` and expression operator precedence/associativity) in `docs/technical-report.md`, explaining how grammar disambiguation or precedence rules resolve them.
  5. Test expressions, conditionals, and loops and verify trace outputs match expected parse derivations.
- **Definition of Done:** Bottom-up parser successfully parses target constructs, emits clear shift/reduce trace demonstrations, and conflict-resolution analysis is documented in the technical report.

---

### Week 5: Semantic Analysis
- **Syllabus Requirement:** Implement semantic analysis for Zara: type checking, scope management, function and method validation, and array and stack type consistency. Test with semantically valid and invalid programs.
- **How We Will Execute It:**
  1. Expand the Week 1 symbol table into a full hierarchical scope stack (global scope, class scope, subprogram scope, block/loop scope).
  2. Implement AST visitor/traversal passes for:
     - **Declaration & Scope Checks:** undeclared identifiers, duplicate declarations in the same scope, variable shadowing rules.
     - **Type Checking:** operand compatibility for `*`, `/`, `-`, `>`, `==`, assignment compatibility (`=`), boolean conditions in `if-else`, `do-while`, and `for`.
     - **Subprogram Validation:** argument count, argument types, and return type matching for functions and methods.
     - **Array & Stack Consistency:** element type enforcement, integer indexing for arrays, and type-safe push/pop/peek operations for stacks.
  3. Author valid and invalid semantic test suites (`samples/invalid/week05_semantic_errors.zara`) covering each rule above.
- **Definition of Done:** Semantic analyzer catches all target semantic errors with clear diagnostics while passing all valid Zara programs.

---

### Week 6: Syntax-Directed Translation
- **Syllabus Requirement:** Implement syntax-directed translation (SDT) rules for Zara expressions, loops, and subprograms using synthesized attributes to generate intermediate instructions, and demonstrate the translation process on sample Zara programs.
- **How We Will Execute It:**
  1. Formalize SDT rules (grammar productions paired with semantic actions and synthesized attributes such as `.place` / `.addr`, `.code`, `.true`/`.false` or control labels) in `docs/zara-spec.md`.
  2. Implement attribute evaluation over the AST / parser actions for arithmetic/relational expressions, `if-else`, `do-while`, `for` loops, and subprogram definitions/calls.
  3. Add a trace/dump mode showing synthesized attributes and generated intermediate instructions step by step.
  4. Test translation on multi-construct sample programs and document the SDT attribute tables in `docs/technical-report.md`.
- **Definition of Done:** SDT module translates expressions, loops, and subprograms via synthesized attributes and demonstrates step-by-step intermediate instruction emission.

---

### Week 7: Intermediate Representation
- **Syllabus Requirement:** Develop a Three-Address Code (TAC) generator for Zara programs covering arithmetic operations, control structures, and method calls. Test and verify generated intermediate instructions.
- **How We Will Execute It:**
  1. Standardize the TAC instruction format (e.g., binary ops `t1 = a * b`, copy `x = t1`, conditional/unconditional jumps `ifFalse t1 goto L1` / `goto L2`, labels `L1:`, parameters `param x`, calls `t2 = call f, n`, array/stack/method ops, `return`).
  2. Implement temporary variable (`t0, t1, ...`) and label (`L0, L1, ...`) generators.
  3. Implement TAC emitters for arithmetic/relational expressions, assignments, `if-else`, `do-while`, `for` loops, functions, method calls, and array/stack operations.
  4. Verify generated TAC with unit tests and optional TAC interpreter/dry-run verification on sample Zara programs.
- **Definition of Done:** Complete Zara programs compile into well-formed, sequential TAC with verified control-flow labels and temporary usage.

---

### Week 8: Code Optimization
- **Syllabus Requirement:** Implement constant folding, dead code elimination, and loop-invariant code motion. Demonstrate how these techniques optimize Week 7's TAC and compare code before and after optimization.
- **How We Will Execute It:**
  1. Build a basic-block and Control-Flow Graph (CFG) / loop detector over the Week 7 TAC representation so optimizations can reason safely about jumps and loop boundaries.
  2. Implement the three required optimization passes:
     - **Constant Folding** (plus optional constant propagation where helpful to expose foldable expressions).
     - **Dead Code Elimination** (removing unreachable blocks after unconditional jumps/returns and unused temporary/variable assignments).
     - **Loop-Invariant Code Motion (LICM)** (identifying loop blocks/headers, finding computations whose operands are defined outside the loop or invariant, and hoisting them safely to the loop pre-header).
  3. Build a side-by-side comparison printer (`before optimization` vs `after optimization` with instruction-count metrics) for sample Zara programs containing constant expressions, dead branches/assignments, and loop-invariant computations.
  4. Add tests confirming semantics are preserved and expected instructions are eliminated/hoisted.
- **Definition of Done:** All three optimizations run cleanly on Week 7 TAC, produce demonstrable before/after comparisons, and pass verification tests.

---

### Week 9: Object-Oriented Code
- **Syllabus Requirement:** Extend the Zara compiler to support classes, inheritance, objects, and methods. Demonstrate class hierarchies and either method overloading or inheritance. Test object creation and method calls.
- **How We Will Execute It:**
  1. Extend the lexer, parser, symbol table, semantic analyzer, SDT, and TAC generator to support `class` definitions, fields, constructors/object instantiation, inheritance (parent/subclass resolution, cycle detection in inheritance hierarchies), and method dispatch (inheritance/overriding and/or method overloading—explicitly choose and document which variant(s) are supported).
  2. Represent object memory layout (field offsets including inherited fields) and method resolution/vtable or name-mangled call targets in semantic analysis and TAC.
  3. Write sample OOP Zara programs demonstrating a class hierarchy, object creation, field access, inherited/overloaded method calls, and invalid OOP cases (e.g., missing superclass, cyclic inheritance, invalid method call).
- **Definition of Done:** Full front-end + IR pipeline handles classes, inheritance, objects, and method calls end to end with passing valid and invalid OOP tests.

---

### Week 10: Machine Code Generation
- **Syllabus Requirement:** Extend the Zara compiler to generate low-level assembly or machine instructions for arithmetic expressions, control flow, method calls, and object creation. Demonstrate translation into target instructions.
- **How We Will Execute It:**
  1. Finalize the target instruction mapping documented in Phase 0 (register/stack allocation plan, calling convention, stack frame layout for locals/params, label emission, and object allocation/field offset addressing).
  2. Implement target code lowering from optimized TAC to low-level assembly/machine instructions for:
     - Arithmetic and comparison operations (`*`, `/`, `-`, `>`, `==`) and assignments (`=`)
     - Control flow branches and loop jumps (`if-else`, `do-while`, `for`)
     - Function and method calls (argument passing, return values, method dispatch)
     - Object creation and field/array/stack operations
  3. Test compilation of comprehensive Zara programs from source `.zara` through target assembly output and verify instruction sequences.
- **Definition of Done:** End-to-end compiler emits readable, structurally valid target assembly/machine code for arithmetic, control flow, method calls, and object creation.

---

### Week 11: Error Handling and Recovery
- **Syllabus Requirement:** Implement lexical, syntax, and semantic error handling with meaningful error messages and recovery mechanisms. Test with Zara programs containing errors and demonstrate the fully integrated compiler.
- **How We Will Execute It:**
  1. Standardize a unified `Diagnostic` / `CompilerError` reporter across all compiler phases (phase name, line/column, error code/message, source snippet pointer).
  2. Implement and verify recovery strategies per phase so the compiler reports multiple errors without crashing on the first fault:
     - **Lexical recovery:** skip offending character(s)/recover at token boundaries and continue scanning.
     - **Syntax recovery:** panic-mode synchronization (advance to synchronizing tokens such as `;`, `}`, or statement keywords like `if`, `for`, `do`, `class`, type keywords) and/or phrase-level recovery.
     - **Semantic recovery:** insert sentinel/error types to prevent cascading false-positive type errors on downstream expressions.
  3. Build an end-to-end error test suite (`samples/invalid/week11_all_errors.zara`) containing combined lexical, syntax, and semantic errors.
  4. Run final full-pipeline integration tests (both top-down and bottom-up parsers, optimization toggles, OOP, and codegen) and freeze `main` for submission.
- **Definition of Done:** Compiler gracefully recovers and reports clear lexical, syntax, and semantic diagnostics; all sample programs and automated tests pass cleanly.

---

## 4. Team Contribution Matrix Template

Fill in the 5 group member names and rotate primary ownership (`Lead`), testing (`Tests`), and documentation/review (`Review/Docs`) across the 11 weeks so every student contributes visibly to coding, testing, documentation, and presentations:

| Phase / Week | Member 1 (Leader) | Member 2 | Member 3 | Member 4 | Member 5 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Week 1:** Symbol Table & Spec | | | | | |
| **Week 2:** Lexical Analysis | | | | | |
| **Week 3:** Top-Down Parser | | | | | |
| **Week 4:** Bottom-Up Parser | | | | | |
| **Week 5:** Semantic Analysis | | | | | |
| **Week 6:** Syntax-Directed Translation | | | | | |
| **Week 7:** TAC Generation | | | | | |
| **Week 8:** Code Optimization | | | | | |
| **Week 9:** Object-Oriented Support | | | | | |
| **Week 10:** Machine Code Gen | | | | | |
| **Week 11:** Error Recovery & Integration | | | | | |

---

## 5. Week 11 Final Submission & Video Presentation Plan

### 5.1 Final Submission Checklist
At the end of Week 11, verify all 6 required items from [zara project.pdf](./zara%20project.pdf):
1. **GitHub Repository Link:** Complete Zara compiler source code (`Zara-Compiler-2026-GroupX`), visible branches/PRs/commits from all 5 members, lecturer & tutor invited as collaborators.
2. **YouTube Video Link:** Uploaded final group presentation and demonstration (**maximum 15 minutes**), with all 5 members participating.
3. **Project Documentation (`README.md`):** Group members, registration numbers, responsibilities, setup/installation steps, execution commands, and supported Zara language features.
4. **Technical Report (`docs/technical-report.md` / PDF):** Compiler architecture, per-phase implementation details, bottom-up conflict resolution, SDT/TAC/optimization comparisons, testing methodology, challenges, and conclusions.
5. **Sample Programs (`samples/`):** Curated valid and invalid `.zara` programs demonstrating successful end-to-end compilation and lexical/syntax/semantic error detection.
6. **Group Contribution Report (`docs/contribution-report.md` / PDF):** Verified breakdown of coding, testing, documentation, and presentation tasks performed by each of the 5 members.

### 5.2 Compulsory YouTube Video Storyboard (<= 15 Minutes)
Budget time strictly (~13.5–14.5 minutes total to stay safely under the 15-minute cap) and assign speaking segments across all 5 members:

| Time | Segment (Required by Brief) | Presenter(s) | Content to Cover |
| :--- | :--- | :--- | :--- |
| `0:00 – 1:00` | **1. Group Introduction** | Group Leader + All 5 briefly | Introduce the Zara Compiler project and identify all 5 members (names & roles). |
| `1:00 – 2:30` | **2. Compiler Architecture** | Member 1 / Member 2 | End-to-end pipeline diagram (Source → Lexer → Parsers → Semantic/Symbol Table → SDT/TAC → Optimizer → Codegen & Error Handler). |
| `2:30 – 7:00` | **3. Implementation Explanation** | Split across all 5 members | Concise walkthrough of Symbol Table, Lexical Analysis, Top-Down & Bottom-Up Parsing (conflict resolution), Semantic Analysis, SDT/TAC, Optimizations, OOP, and Target Codegen. |
| `7:00 – 10:30` | **4. Live Demonstration** | Member 3 / Member 4 | Run valid `.zara` sample programs live (covering types, loops, OOP, TAC before/after optimization, and target assembly output). |
| `10:30 – 12:30` | **5. Error Handling Demo** | Member 5 | Run invalid `.zara` sample programs showing lexical, syntax, and semantic error messages and recovery. |
| `12:30 – 13:30` | **6. GitHub Repository Tour** | Group Leader | Show repo structure, branches, PRs, commit history, and GitHub Insights proving contributions from all 5 members. |
| `13:30 – 14:30` | **7. Conclusion** | Assigned Member(s) | Summarize achievements, key technical challenges encountered, and lessons learned. |

**Pre-recording checks:** Rehearse once with a timer, verify screen readability (large terminal/editor font), test all live demo commands beforehand, and confirm audio clarity for all 5 speakers before uploading to YouTube.
