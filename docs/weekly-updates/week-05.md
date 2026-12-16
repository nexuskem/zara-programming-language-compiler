# Week 5 Progress Update - Semantic Analysis

Branch: `week05/semantic-analysis`

## What Was Done
- Implemented `SemanticType`, `SemanticSymbol`, `SemanticAnalysisResult`, and `SemanticAnalyzer` in [src/semantic_analyzer.py](../../src/semantic_analyzer.py).
- Added a two-pass scoped environment that collects class names, class members, function signatures, and global declarations before checking bodies and initializers.
- Added type checking for declarations, expressions, assignments, conditions, calls, indexing, member access, `new`, and array literals, including `Integer` → `Float` promotion.
- Added function and method validation: duplicate parameters, argument count/type checks, return-type checks, `Void` return rules, and missing-return detection.
- Added class validation: unknown superclasses, inheritance cycles, `this`/`super` context, inherited member lookup, and subclass-to-superclass assignment.
- Added array and stack consistency checks: `Integer` sizes and indices, consistent array literal element types, and typed `push`/`pop`/`peek`/`isEmpty`.
- Collected multiple `SemanticErrorItem`s per pass with line/column pointers via `format_errors`.
- Added the Week 5 demo runner and `week5` CLI command in [src/week05_demo.py](../../src/week05_demo.py) and [src/main.py](../../src/main.py).
- Added [samples/valid/week05_semantics.zara](../../samples/valid/week05_semantics.zara) and [samples/invalid/week05_semantic_errors.zara](../../samples/invalid/week05_semantic_errors.zara).
- Added unit, sample, and CLI tests in [tests/test_semantic_analyzer.py](../../tests/test_semantic_analyzer.py).

## How to Run
```bash
python3 -m unittest discover -s tests -v
python3 -m src.main week5 samples/valid/week05_semantics.zara
python3 -m src.main week5 samples/invalid/week05_semantic_errors.zara
```

## Next (Week 6)
- Add syntax-directed translation rules with synthesized attributes (`.place`, `.code`, labels) for expressions, loops, and subprograms, plus a step-by-step evaluation trace.
