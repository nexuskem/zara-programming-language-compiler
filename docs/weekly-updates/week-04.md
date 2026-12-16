# What Was Done on Week 04

* Defined the Zara bottom-up grammar and production rules, including operator precedence and associativity, in [src/grammar.py](https://github.com/nexuskem/zara-programming-language-compiler/blob/week04/syntax-analysis-bottom-up/src/grammar.py).
* Implemented the SLR(1) parsing-table generator in [src/lr_table.py](https://github.com/nexuskem/zara-programming-language-compiler/blob/week04/syntax-analysis-bottom-up/src/lr_table.py), including FIRST/FOLLOW sets, LR(0) item sets, ACTION/GOTO tables, and shift/reduce and reduce/reduce conflict detection.
* Implemented the Shift-Reduce parser in [src/parser.py](https://github.com/nexuskem/zara-programming-language-compiler/blob/week04/syntax-analysis-bottom-up/src/parser.py), including parsing-stack management, AST construction, syntax-error reporting, and a step-by-step parsing trace.
* Added AST node definitions in [src/ast_nodes.py](https://github.com/nexuskem/zara-programming-language-compiler/blob/week04/syntax-analysis-bottom-up/src/ast_nodes.py) and connected the lexer, grammar, parsing table, and parser.
* Added command-line options in [src/main.py](https://github.com/nexuskem/zara-programming-language-compiler/blob/week04/syntax-analysis-bottom-up/src/main.py) for `--trace`, `--ast`, `--conflicts`, `--raw-conflicts`, and `--states`.
* Added valid and invalid Zara sample programs covering arithmetic expressions, conditionals, loops, dangling-else handling, malformed tokens, missing delimiters, and syntax errors.
* Added parser tests in [tests/test_parser.py](https://github.com/nexuskem/zara-programming-language-compiler/blob/week04/syntax-analysis-bottom-up/tests/test_parser.py), together with the Week 4 architecture diagram and automated diagram-generation workflow.

## How to Run

Run these commands from the project root:

```bash
python src/main.py samples/valid/arithmetic.zara --trace --ast
python src/main.py --conflicts
python src/main.py --raw-conflicts
python src/main.py --states
python scripts/run_samples.py
python -m unittest discover -s tests -v
```

## Next (Week 5)

* Implement semantic analysis for Zara, including type checking, scope management, function and method validation, and array and stack type consistency.
* Test the semantic analyzer using programs containing both correct and incorrect semantic constructs.
