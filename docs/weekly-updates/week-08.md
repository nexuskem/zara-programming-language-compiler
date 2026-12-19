# Week 8 Progress Update - Code Optimization

Branch: `week08/code-optimization`

## What Was Done
- Implemented basic block partitioning, Control Flow Graph (CFG) construction, dominator computation, and natural loop detection in [src/cfg.py](../../src/cfg.py).
- Implemented the fixed-point TAC optimizer in [src/optimizer.py](../../src/optimizer.py) with:
  - **Constant folding** (plus intra-block constant propagation, unary negation, string equality, division-by-zero safety guard, and constant branch folding).
  - **Dead code elimination** (unreachable basic block removal, post-terminator unreachable instruction removal, backward liveness-based dead assignment removal, unused local `declare` cleanup, and redundant jump/label cleanup).
  - **Loop-invariant code motion (LICM)** (hoisting pure scalar invariants and matching local declarations out of `for`, `while`, `do-while`, and nested loops, creating explicit preheader labels when a loop header has multiple external predecessors).
- Added before/after unified diff output (`format_diff()`), itemized optimization logs (`format_changes()`), quantitative pass statistics (`format_stats()`), and post-optimization TAC verification via `verify_tac`.
- Added the Week 8 demo runner and `week8` CLI subcommand (`--blocks`, `--no-diff`, `--no-changes`, `--opt-only`) in [src/week08_demo.py](../../src/week08_demo.py) and [src/main.py](../../src/main.py).
- Added [samples/valid/week08_optimization.zara](../../samples/valid/week08_optimization.zara) and unit/integration/equivalence tests in [tests/test_optimizer.py](../../tests/test_optimizer.py).
- Updated [docs/technical-report.md](../technical-report.md), [docs/contribution-report.md](../contribution-report.md), [README.md](../../README.md), and regenerated [docs/architecture.svg](../architecture.svg).

## How to Run
```bash
pytest -v
python3 -m src.main week8 samples/valid/week08_optimization.zara
python3 -m src.main week8 samples/valid/week08_optimization.zara --blocks
python3 -m src.main week8 samples/valid/week08_optimization.zara --opt-only
```

## Next (Week 9)
- Extend the compiler pipeline and TAC for complete object-oriented support (classes, inheritance, object instantiation, inherited layouts, method dispatch/overloading).
