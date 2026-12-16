# Technical Report - Bottom-Up Syntax Analysis

## 1. Approach
A bottom-up parser builds the parse tree from the leaves upward: it **shifts** tokens onto a stack and
**reduces** the top of the stack to a nonterminal whenever it matches the right-hand side of a production
(the reverse of a rightmost derivation). We implemented an **SLR(1)** parser:

1. Compute FIRST / FOLLOW sets (`lr_table.py`).
2. Build the canonical collection of **LR(0) item sets** (closure + goto) - **66 states** for Zara.
3. Fill the ACTION/GOTO tables: shift on terminals after the dot, reduce on `FOLLOW(A)` for completed items,
   accept on `$` for `Program' -> Program •`.
4. Run the table-driven shift-reduce driver (`parser.py`), which records each step (`--trace`).

## 2. Demonstration: `let r = 1 + 2 * 3;`
`python src/main.py FILE --trace` shows 19 steps. The key decision is at step 10, stack
`... Expr + Expr`, lookahead `*`: the parser **shifts** (because `*` binds tighter than `+`), so `2 * 3` is
reduced first (step 13) and `+` last (step 14) - giving `1 + (2 * 3)`.

## 3. Parsing conflicts
The grammar is intentionally ambiguous. Without any rules the table builder reports
**196 shift/reduce conflicts and 0 reduce/reduce conflicts** (`--raw-conflicts`).
They come from two sources:

| Source | Example state item set | Why it conflicts |
|---|---|---|
| Binary operators | `Expr -> Expr + Expr •` and `Expr -> Expr • * Expr` | After `a + b` with lookahead `*`: reduce `+` or shift `*`? |
| Dangling else | `Stmt -> if ( Expr ) Stmt •` and `Stmt -> if ( Expr ) Stmt • else Stmt` | With lookahead `else`: reduce the inner `if` or shift `else`? |

## 4. How ambiguities are resolved
The same rules as yacc/bison, implemented in `LRTable._place`:

* **Shift/reduce:** compare the precedence of the rule (its `%prec`, else its last terminal) with the
  lookahead token.
  * rule > token -> **reduce**; rule < token -> **shift**
  * equal: `left` -> reduce, `right` -> shift, `nonassoc` -> **syntax error**
  * no precedence on either side -> **shift** (default)
* **Reduce/reduce:** choose the production that appears first in the grammar (none occur in Zara).

Result with the precedence table (`--conflicts`): of the 196 conflicts, **108 -> reduce, 68 -> shift,
20 -> error** (e.g. `1 < 2 < 3`, `a == b != c`). No conflict is left unresolved, and the final tables are
deterministic.

| Ambiguity | Resolution | Effect |
|---|---|---|
| `a + b * c` | `*` > `+` -> shift | `a + (b * c)` |
| `a - b - c` | `-` left-assoc -> reduce | `(a - b) - c` |
| `-a * b` | `UMINUS` > `*` -> reduce | `(-a) * b` |
| `a < b < c` | `<` nonassoc | syntax error |
| `if (a) if (b) x; else y;` | `else` > `IFX` -> shift | `else` belongs to the inner `if` |

## 5. Error reporting
When the ACTION entry is empty (or an `err` entry from a nonassoc conflict), the driver raises `ParseError`
with the line/column, the offending token and the list of terminals that **were** acceptable in that state,
e.g. `unexpected 'print'; expected one of: !=, %, &&, ), *, +, -, /, ;, ...`.

## 6. Top-down vs bottom-up (this project)
| | Top-down (Week 3) | Bottom-up (Week 4) |
|---|---|---|
| Grammar | must be unambiguous, non-left-recursive | may be left-recursive and use precedence declarations |
| Derivation | leftmost | reverse rightmost |
| Operator precedence | encoded as grammar levels | encoded in the table builder |
| Dangling else | restructured/hand-coded | shift preference via precedence |
