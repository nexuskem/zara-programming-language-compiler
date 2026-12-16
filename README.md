# Zara Programming Language Compiler - Week 4: Syntax Analysis (Bottom-Up)

Week 4 task: **Syntax Analysis - Bottom-Up Parsing**. A shift-reduce **SLR(1)** parser for the
Zara language supporting arithmetic expressions, conditionals and loops, with parsing-conflict
detection and yacc-style ambiguity resolution.

## Quick start

```bash
python src/main.py samples/valid/arithmetic.zara --trace --ast   # parse + show shift/reduce steps + AST
python src/main.py --conflicts                                    # conflicts and how precedence resolves them
python src/main.py --raw-conflicts                                # conflicts with NO precedence rules
python src/main.py --states                                       # dump LR(0) item sets
python scripts/run_samples.py                                     # all valid/invalid samples
python -m unittest discover -s tests -v                           # unit tests
```
Requires Python 3.9+ (standard library only).

## Layout

```
.github/workflows/update-diagram.yml   CI: tests + regenerate docs/architecture.svg
docs/
  weekly-updates/                      one report per week
  architecture.svg                     pipeline diagram
  contribution-report.md
  technical-report.md                  theory, conflicts, resolutions
  zara-spec.md                         tokens + grammar + precedence
samples/valid | samples/invalid        inputs that must parse / must be rejected
scripts/                             run_samples.py, generate_diagram.py
src/                                 lexer, grammar, lr_table, parser, ast_nodes, main
tests/                               unit tests
```

## Week 4 work

See [docs/weekly-updates/week-04.md](docs/weekly-updates/week-04.md) for the weekly implementation report.

## Architecture

![architecture](docs/architecture.svg)
