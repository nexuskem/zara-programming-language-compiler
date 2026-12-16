# Zara Language Specification

Implementation language: Python 3 (`>= 3.10`, standard library only, `pytest` / `unittest` for testing)
Syntax style: C/Java-like (`;` at the end of statements, `{ }` for blocks)
Project brief: [zara project.pdf](../zara%20project.pdf)

---

## 1. Lexical Rules

### Comments and Whitespace
- Single-line comments: `// ...`
- Multi-line comments: `/* ... */`
- Spaces, tabs, and newlines separate tokens and are ignored outside string literals.

### Keywords
- Types: `Integer`, `Float`, `String`, `Array`, `Stack`, `Void`
- Control flow: `if`, `else`, `do`, `while`, `for`
- Subprograms and OOP: `function`, `method`, `class`, `extends`, `new`, `return`, `this`, `super`

### Identifiers and Literals
- Identifiers: `[A-Za-z_][A-Za-z0-9_]*` (cannot be a keyword)
- Integer literals: `[0-9]+` (e.g., `0`, `42`)
- Float literals: `[0-9]+\.[0-9]+` (e.g., `3.14`, `50.5`)
- String literals: `"([^"\\]|\\.)*"` (e.g., `"CCS3207"`)

### Operators and Punctuation
- Operators: `=` (assign), `*` (multiply), `/` (divide), `-` (subtract), `>` (greater than), `==` (equals)
- Punctuation / delimiters: `;`, `,`, `:`, `.`, `(`, `)`, `{`, `}`, `[`, `]`, `<`, `>` (angle brackets are used in `Array<T>` and `Stack<T>` declarations; the parser tells apart `>` as greater-than vs closing angle bracket by context)

### Token Types (Week 2 Lexer)

| Category | Token Type | Pattern / Lexemes |
| :--- | :--- | :--- |
| Data Types | `INTEGER`, `FLOAT`, `STRING`, `ARRAY`, `STACK`, `VOID` | `Integer`, `Float`, `String`, `Array`, `Stack`, `Void` |
| Control Keywords | `IF`, `ELSE`, `DO`, `WHILE`, `FOR` | `if`, `else`, `do`, `while`, `for` |
| OOP / Subprogram Keywords | `FUNCTION`, `METHOD`, `CLASS`, `EXTENDS`, `NEW`, `RETURN`, `THIS`, `SUPER` | `function`, `method`, `class`, `extends`, `new`, `return`, `this`, `super` |
| Identifiers | `IDENTIFIER` | `[A-Za-z_][A-Za-z0-9_]*` (excluding keywords) |
| Literals | `INT_LITERAL`, `FLOAT_LITERAL`, `STRING_LITERAL` | `[0-9]+`, `[0-9]+\.[0-9]+`, `"([^"\\]|\\.)*"` |
| Operators | `EQ`, `ASSIGN`, `MUL`, `DIV`, `MINUS`, `GT` | `==`, `=`, `*`, `/`, `-`, `>` |
| Delimiters | `LT`, `SEMICOLON`, `COMMA`, `COLON`, `DOT`, `LPAREN`, `RPAREN`, `LBRACE`, `RBRACE`, `LBRACKET`, `RBRACKET` | `<`, `;`, `,`, `:`, `.`, `(`, `)`, `{`, `}`, `[`, `]` |
| End of Input | `EOF` | End-of-file sentinel |

Matching order notes:
- Comments (`//...`, `/*...*/`) and whitespace are matched and skipped before operators like `/`.
- `==` is matched before `=`.
- Malformed numbers (e.g. `12.`, `.5`, `12.3.4`, `12abc`) are rejected before `FLOAT_LITERAL` / `INT_LITERAL`.
- `FLOAT_LITERAL` is matched before `INT_LITERAL`.
- Identifiers are matched as a full word first, then checked against the keyword map so names like `ifCount` stay `IDENTIFIER`.

---

## 2. Data Types & Declarations

| Type | Examples | Notes |
| :--- | :--- | :--- |
| `Integer` | `Integer count = 10;` / `Integer total;` | Whole numbers |
| `Float` | `Float rate = 2.5;` / `Float avg;` | Decimal numbers |
| `String` | `String code = "CCS3207";` | Text values |
| `Array` | `Array<Integer> scores[5];` / `Array<String> names = ["Brian", "Mercy"];` | Typed array, zero-indexed (`scores[0]`) |
| `Stack` | `Stack<Integer> undoStack;` | Typed LIFO stack (`.push(val)`, `.pop()`, `.peek()`, `.isEmpty()`) |
| `Void` | `function logStatus(): Void { ... }` | Return type for subprograms with no return value |

---

## 3. Operator Precedence

From highest to lowest:

| Level | Group | Operators | Associativity |
| :--- | :--- | :--- | :--- |
| 1 (Highest) | Primary / Postfix | `()`, `[]`, `.` | Left-to-right |
| 2 | Multiplicative | `*`, `/` | Left-to-right |
| 3 | Subtractive | `-` | Left-to-right |
| 4 | Relational | `>` | Left-to-right |
| 5 | Equality | `==` | Left-to-right |
| 6 (Lowest) | Assignment | `=` | Right-to-left |

---

## 4. Control Flow

### `if-else`
```zara
if (score > passingMark) {
    status = "PASS";
} else {
    status = "FAIL";
}
```

### `do-while`
```zara
do {
    attempts = attempts - 1;
} while (attempts > 0);
```

### `for`
```zara
for (Integer i = 5; i > 0; i = i - 1) {
    // loop body
}
```

---

## 5. Subprograms & OOP Syntax

### Functions
```zara
function computeScaledScore(Integer rawScore, Float weight): Float {
    Float scaled = rawScore * weight;
    return scaled;
}
```

### Classes, Inheritance, and Methods (Week 9)
```zara
class CourseEntity {
    String id;

    method getId(): String {
        return this.id;
    }
}

class StudentRecord extends CourseEntity {
    Integer marks;

    method getMarks(): Integer {
        return this.marks;
    }
}
```

Creating an object:
```zara
StudentRecord rec = new StudentRecord();
```

---

## 6. Semantic Rules (Week 5)

The semantic analyzer enforces the following rules after parsing:

- **Scopes:** declarations are visible in their scope and nested scopes; shadowing an outer declaration is allowed, but redeclaring a name in the same scope is an error.
- **Types:** variables and fields may use `Integer`, `Float`, `String`, `Array<T>`, `Stack<T>`, or a declared class; `Void` is only valid as a subprogram return type. `Integer` values may be assigned to `Float` targets.
- **Expressions:** arithmetic (`-`, `*`, `/`) requires numeric operands and yields `Float` when either side is `Float`; `>` requires numeric operands; `==` compares numeric, `String`, `Boolean`, or related class values. Both produce a boolean condition value.
- **Subprograms:** argument counts and types must match the declaration, return statements must match the declared return type, `Void` functions cannot return values, and non-`Void` functions must return on all paths.
- **Classes:** superclasses must exist and inheritance must be acyclic; `this` and `super` are only valid in class context; member access resolves through the inheritance chain; a subclass instance is assignable to a superclass variable.
- **Arrays and stacks:** array sizes and indices must be `Integer`; array literals must have a consistent element type; indexing yields the element type; `push`, `pop`, `peek`, and `isEmpty` enforce the declared stack element type.

---

## 7. Target Assembly Notes (Week 10)

In Week 10, Three-Address Code will lower to `ZaraASM`, a simple register-based assembly format with:
- Virtual registers (`R0`, `R1`, ...) plus frame/stack pointers (`FP`, `SP`)
- Math and comparison instructions (`MUL`, `DIV`, `SUB`, `CMP`)
- Memory and container ops (`LOAD`, `STORE`, `PUSH`, `POP`, `ALLOC_ARRAY`, `ALLOC_OBJ`)
- Branch and call instructions (`JMP`, `JG`, `JEQ`, `JNE`, `CALL`, `RET`) with labels (`L0:`, `func_name:`)
