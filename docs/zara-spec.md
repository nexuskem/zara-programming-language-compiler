# Zara Language Specification (Week 4 - Bottom-Up Parsing)

## Tokens
| Class | Lexemes |
|---|---|
| Keywords | `let` `print` `if` `else` `while` |
| Identifier (`id`) | `[A-Za-z_][A-Za-z0-9_]*` |
| Number (`num`) | `123`, `3.14` |
| Operators | `+ - * / % == != < > <= >= && \|\| !` and `=` |
| Delimiters | `( ) { } ;` |
| Comments | `// to end of line` |

## Grammar (ambiguous on purpose)
```
Program -> Stmts
Stmts   -> Stmts Stmt | ε
Stmt    -> let id = Expr ;
         | id = Expr ;
         | print Expr ;
         | if ( Expr ) Stmt
         | if ( Expr ) Stmt else Stmt
         | while ( Expr ) Stmt
         | { Stmts }
Expr    -> Expr op Expr        op ∈ { || && == != < > <= >= + - * / % }
         | - Expr | ! Expr
         | ( Expr )
         | num | id
```
`Stmts` is left-recursive, which is the natural (and stack-efficient) form for LR parsing.

## Precedence and associativity (low -> high)
| Level | Operators | Associativity |
|---|---|---|
| 1 | `if (c) S` (`%prec IFX`) | nonassoc, lower than `else` |
| 2 | `else` | nonassoc |
| 3 | `\|\|` | left |
| 4 | `&&` | left |
| 5 | `==` `!=` | nonassoc |
| 6 | `<` `>` `<=` `>=` | nonassoc |
| 7 | `+` `-` | left |
| 8 | `*` `/` `%` | left |
| 9 | unary `-` `!` (`%prec UMINUS`) | right |
