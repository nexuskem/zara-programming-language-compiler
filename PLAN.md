# Zara Compiler Project Plan

**Course:** CCS 3207 Compiler Construction (Year 3.2)  
**Duration:** 11 Weeks | **Team:** 5 Students  
**Reference:** [zara project.pdf](./zara%20project.pdf)

---

## 1. Language Scope
Our Zara compiler will support:
- **Types:** `Integer`, `Float`, `String`, `Array`, `Stack`
- **Operators:** `=`, `*`, `/`, `-`, `>`, `==`
- **Control Flow:** `if-else`, `do-while`, `for`
- **Subprograms & OOP:** Functions, methods, classes, objects, and inheritance

---

## 2. Setup & Workflow

- **Repo & Team:** Rename repo to `Zara-Compiler-2026-GroupX`, add all 5 members plus the lecturer and tutor as collaborators, and keep `README.md` updated with member details, roles, and run instructions.
- **Git Rules:** Keep `main` stable. Work on weekly branches (e.g., `week02/lexer`), open PRs reviewed by a teammate, and drop a quick summary in `docs/weekly-updates/` every week.
- **Tech Stack:** Python 3 (standard library + `pytest`/`unittest`) so anyone can run it without dependency headaches.
- **Syntax & Target:** C/Java-style syntax (`;` terminators, `{ }` blocks). Precedence: `*`/`/` → `-` → `>` → `==` → `=`. Compile down to `ZaraASM`, a simple register-based educational assembly.

### Folder Layout
```text
├── README.md                  # Team info & setup
├── PLAN.md                    # This plan
├── docs/
│   ├── zara-spec.md           # Grammar & syntax rules
│   ├── technical-report.md    # Phase write-ups
│   ├── contribution-report.md # Weekly member logs
│   └── weekly-updates/        # week-01.md .. week-11.md
├── src/                       # Compiler modules
├── samples/                   # valid/ and invalid/ .zara files
└── tests/                     # Unit & integration tests
```

---

## 3. 11-Week Roadmap

Each week follows the same loop: agree on I/O formats → branch & code → write `.zara` test cases → run tests & merge PRs → log weekly update.

- **Week 1: Symbol Table** — Define Zara syntax in `zara-spec.md`. Build `SymbolTable` (`add`, `update`, `search`, `retrieve`, nested scopes) for all 5 types and subprograms. Demo with `week01_symbols.zara`.
- **Week 2: Lexer** — Build a regex tokenizer (longest-match first, skipping comments/whitespace) that tracks line/column numbers and flags bad characters, malformed numbers, and unclosed strings.
- **Week 3: Top-Down Parser** — Remove left recursion from the grammar and build a recursive descent parser that outputs an AST for expressions, loops, conditionals, and functions.
- **Week 4: Bottom-Up Parser** — Build a Shift-Reduce (LR) parser for expressions and control flow. Print step-by-step stack traces (`SHIFT`, `REDUCE`, `ACCEPT`) and document how we resolved conflicts (like dangling `else`).
- **Week 5: Semantic Analysis** — Walk the AST with a full scope stack to catch undeclared/duplicate variables, type mismatches, bad function arguments/returns, and invalid `Array`/`Stack` operations.
- **Week 6: Syntax-Directed Translation** — Add synthesized attributes (`.place`, `.code`, labels) for expressions, loops, and subprograms, plus a trace mode printing step-by-step evaluations.
- **Week 7: Intermediate Code (TAC)** — Lower programs into Three-Address Code (`t0`, `L0`, jumps, `param`/`call`, array/stack ops) and verify jump targets.
- **Week 8: Code Optimization** — Split TAC into basic blocks and implement constant folding, dead code elimination, and loop-invariant code motion. Add a before/after diff view.
- **Week 9: OOP Support** — Extend all front-end phases and TAC for `class`, `extends`, `new`, `this`, `super`, inherited field layouts, cycle detection, and method dispatch/overloading.
- **Week 10: Machine Code Generation** — Map TAC instructions to `ZaraASM` (registers, stack frames, calling conventions, object offsets) and run end-to-end compilation tests.
- **Week 11: Error Recovery & Polish** — Unify error formatting across phases. Add lexer skipping, parser panic-mode recovery, and semantic error sentinels so multiple errors report cleanly in one pass. Run full regression tests.

---

## 4. Team Assignments

| Week | Member 1 (Leader) | Member 2 | Member 3 | Member 4 | Member 5 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **W1:** Symbol Table | | | | | |
| **W2:** Lexer | | | | | |
| **W3:** Top-Down Parser | | | | | |
| **W4:** Bottom-Up Parser | | | | | |
| **W5:** Semantic Analysis | | | | | |
| **W6:** SDT | | | | | |
| **W7:** TAC Generation | | | | | |
| **W8:** Optimization | | | | | |
| **W9:** OOP Support | | | | | |
| **W10:** Code Generation | | | | | |
| **W11:** Error Recovery | | | | | |

---

## 5. Final Deliverables & Video Plan

### Submission Checklist
- GitHub repo (`Zara-Compiler-2026-GroupX`) with active PR/commit history and collaborators added
- Updated `README.md`, `technical-report.md` (PDF), and `contribution-report.md` (PDF)
- Valid and invalid `.zara` sample programs
- Unlisted YouTube demo video (under 15 mins, all 5 members speaking)

### Video Breakdown (~14 Mins)
| Time | Segment | Lead | Focus |
| :--- | :--- | :--- | :--- |
| **0:00 – 1:00** | Intro | All 5 | Project overview and team introductions |
| **1:00 – 2:30** | Architecture | M1 / M2 | Compiler pipeline from `.zara` to `ZaraASM` |
| **2:30 – 7:00** | Code Walkthrough | All 5 | Key modules: symbol table, parsers, semantics, TAC, optimization, OOP, codegen |
| **7:00 – 10:30** | Live Demo | M3 / M4 | Compiling valid `.zara` files (types, loops, OOP, TAC diffs, assembly) |
| **10:30 – 12:30** | Error Handling | M5 | Running broken `.zara` files to show lexical, syntax, and semantic recovery |
| **12:30 – 13:30** | GitHub Tour | Leader | Repo layout, branches, PRs, and commit logs |
| **13:30 – 14:30** | Wrap-Up | Assigned | Challenges faced and key takeaways |
