"""Unit and integration tests for Week 8 CFG construction and TAC optimization."""

from __future__ import annotations

import contextlib
import io
from pathlib import Path
import unittest

from src.cfg import build_cfg
from src.lexer import Lexer
from src.main import main as cli_main
from src.optimizer import optimize_tac
from src.parser import Parser
from src.semantic_analyzer import SemanticAnalyzer
from src.symbol_table import SymbolTable
from src.tac import TACGenerator
from src.tac_ir import TACInstruction, TACOp, TACProgram
from src.tac_verifier import verify_tac
from src.week08_demo import main as week08_main

ROOT = Path(__file__).resolve().parent.parent
VALID_SAMPLES = sorted((ROOT / "samples" / "valid").glob("*.zara"))
INVALID_SAMPLE = ROOT / "samples" / "invalid" / "week05_semantic_errors.zara"


def _compile_to_tac(source: str) -> TACProgram:
    tokens = Lexer(source).tokenize()
    symbol_table = SymbolTable()
    program = Parser(tokens, source=source, symbol_table=symbol_table).parse()
    sem_result = SemanticAnalyzer(program, source=source).analyze()
    return TACGenerator(symbol_table=symbol_table, semantic_result=sem_result).generate(program)


def _make_tac_program(instructions: list[TACInstruction]) -> TACProgram:
    instrs = tuple(instructions)
    return TACProgram(
        program=None,  # type: ignore[arg-type]
        instructions=instrs,
        subprograms=(),
        temp_count=0,
        label_count=0,
        verification=verify_tac(instrs),
    )


def _eval_simple_tac(
    instructions: tuple[TACInstruction, ...],
    func_name: str,
    args: dict[str, int | float],
) -> tuple[int | float | None, dict[str, dict[int, int | float]]]:
    """Tiny interpreter for straight-line/loop/array TAC to prove semantic equivalence."""
    # Index labels within the target function slice.
    start = next(
        i for i, ins in enumerate(instructions)
        if ins.op == TACOp.FUNC_BEGIN and ins.result == func_name
    )
    end = next(
        i for i in range(start, len(instructions))
        if instructions[i].op == TACOp.FUNC_END
    )
    slice_ins = instructions[start : end + 1]
    labels = {
        ins.result: idx for idx, ins in enumerate(slice_ins) if ins.is_label_def()
    }
    env: dict[str, int | float] = {}
    arrays: dict[str, dict[int, int | float]] = {}

    def _val(tok: str) -> int | float:
        if tok in env:
            return env[tok]
        if "." in tok:
            return float(tok)
        return int(tok)

    pc = 1
    steps = 0
    while pc < len(slice_ins):
        steps += 1
        if steps > 10_000:
            raise RuntimeError("TAC interpreter exceeded step limit.")
        ins = slice_ins[pc]
        op = ins.op
        if op == TACOp.RECEIVE:
            env[ins.result] = args[ins.result]
        elif op == TACOp.DECLARE:
            if ins.arg1.startswith("Array<"):
                arrays[ins.result] = {}
        elif op == TACOp.ASSIGN:
            env[ins.result] = _val(ins.arg1)
        elif op == TACOp.NEG:
            env[ins.result] = -_val(ins.arg1)
        elif op == TACOp.MUL:
            env[ins.result] = _val(ins.arg1) * _val(ins.arg2)
        elif op == TACOp.SUB:
            env[ins.result] = _val(ins.arg1) - _val(ins.arg2)
        elif op == TACOp.DIV:
            a, b = _val(ins.arg1), _val(ins.arg2)
            if ins.data_type == "Float" or isinstance(a, float) or isinstance(b, float):
                env[ins.result] = float(a) / float(b)
            else:
                env[ins.result] = int(int(a) / int(b))
        elif op == TACOp.GT:
            env[ins.result] = 1 if _val(ins.arg1) > _val(ins.arg2) else 0
        elif op == TACOp.EQ:
            env[ins.result] = 1 if _val(ins.arg1) == _val(ins.arg2) else 0
        elif op == TACOp.ARRAY_STORE:
            arrays.setdefault(ins.result, {})[int(_val(ins.arg1))] = _val(ins.arg2)
        elif op == TACOp.ARRAY_LOAD:
            env[ins.result] = arrays[ins.arg1][int(_val(ins.arg2))]
        elif op == TACOp.GOTO:
            pc = labels[ins.result]
            continue
        elif op == TACOp.IF_FALSE:
            if not _val(ins.arg1):
                pc = labels[ins.result]
                continue
        elif op == TACOp.IF_TRUE:
            if _val(ins.arg1):
                pc = labels[ins.result]
                continue
        elif op == TACOp.RETURN:
            return (_val(ins.arg1) if ins.arg1 else None), arrays
        pc += 1
    return None, arrays


class TestBasicBlocksAndCFG(unittest.TestCase):
    def test_splits_straight_line_and_control_flow_blocks(self) -> None:
        source = """
        function demo(Integer n): Integer {
            Integer x = 0;
            for (Integer i = n; i > 0; i = i - 1) {
                x = x - -i;
            }
            return x;
        }
        """
        tac = _compile_to_tac(source)
        cfg = build_cfg(tac.instructions)

        self.assertGreaterEqual(len(cfg.blocks), 4)
        self.assertIn("func_demo", cfg.entry_blocks)
        self.assertEqual(len(cfg.loops), 1)
        loop = cfg.loops[0]
        self.assertEqual(loop.scope, "func_demo")
        self.assertEqual(loop.header_label, "L0")
        rendered = cfg.format_blocks()
        self.assertIn("Detected Natural Loops:", rendered)
        self.assertIn("header=", rendered)

    def test_class_header_scope_isolation(self) -> None:
        source = """
        class Counter {
            Integer count;
            method reset(): Void {
                this.count = 0;
            }
        }
        """
        tac = _compile_to_tac(source)
        cfg = build_cfg(tac.instructions)
        class_blocks = [b for b in cfg.blocks if b.scope == "class:Counter"]
        self.assertGreaterEqual(len(class_blocks), 2)
        for cb in class_blocks:
            self.assertEqual(cb.predecessors, ())
            self.assertEqual(cb.successors, ())

    def test_nested_loops_ordered_innermost_first(self) -> None:
        source = """
        function nested(Integer a, Integer b): Integer {
            Integer total = 0;
            for (Integer i = a; i > 0; i = i - 1) {
                for (Integer j = b; j > 0; j = j - 1) {
                    Integer step = a * 2;
                    total = total - -step;
                }
            }
            return total;
        }
        """
        tac = _compile_to_tac(source)
        cfg = build_cfg(tac.instructions)
        self.assertEqual(len(cfg.loops), 2)
        self.assertLessEqual(len(cfg.loops[0].body_block_ids), len(cfg.loops[1].body_block_ids))


class TestConstantFolding(unittest.TestCase):
    def test_folds_chained_integer_and_float_expressions(self) -> None:
        source = """
        function math(): Integer {
            Integer a = (10 * 4 - 6) / 2;
            Integer b = -7 / 2;
            Float f = (9.0 - 1.5) / 2.5;
            if (f > 2.0) {
                return a - b;
            }
            return 0;
        }
        """
        tac = _compile_to_tac(source)
        opt = optimize_tac(tac)
        text = opt.format_tac()
        changes_text = opt.format_changes()
        # Individual expressions fold first, then propagate and eliminate dead locals.
        self.assertIn("a = 17", changes_text)
        self.assertIn("b = -3", changes_text)
        self.assertIn("f = 3.0", changes_text)
        self.assertIn("return 20", text)
        self.assertNotIn("return 0", text)
        self.assertGreater(opt.stats.constant_folds, 0)
        self.assertEqual(
            _eval_simple_tac(tac.instructions, "func_math", {}),
            _eval_simple_tac(opt.instructions, "func_math", {}),
        )

    def test_preserves_division_by_zero(self) -> None:
        source = """
        function divZero(Integer x): Integer {
            Integer bad = 10 / 0;
            return bad - x;
        }
        """
        tac = _compile_to_tac(source)
        opt = optimize_tac(tac)
        self.assertIn("10 / 0", opt.format_tac())

    def test_folds_constant_branch_and_string_equality(self) -> None:
        instrs = [
            TACInstruction(TACOp.FUNC_BEGIN, "Integer", "", "func_branch", data_type="Integer"),
            TACInstruction(TACOp.EQ, '"abc"', '"abc"', "t0", data_type="Boolean"),
            TACInstruction(TACOp.IF_FALSE, "t0", "", "L0"),
            TACInstruction(TACOp.RETURN, "42"),
            TACInstruction(TACOp.LABEL, "", "", "L0"),
            TACInstruction(TACOp.RETURN, "99"),
            TACInstruction(TACOp.FUNC_END, "", "", "end_func_branch"),
        ]
        opt = optimize_tac(_make_tac_program(instrs))
        text = opt.format_tac()
        self.assertIn("return 42", text)
        self.assertNotIn("99", text)
        self.assertNotIn("L0:", text)
        self.assertTrue(opt.verification.is_valid)

    def test_does_not_fold_stale_constant_across_call_for_global(self) -> None:
        instrs = [
            TACInstruction(TACOp.DECLARE, "Integer", "", "g", data_type="Integer"),
            TACInstruction(TACOp.FUNC_BEGIN, "Void", "", "func_clobber", data_type="Void"),
            TACInstruction(TACOp.ASSIGN, "99", "", "g", data_type="Integer"),
            TACInstruction(TACOp.RETURN),
            TACInstruction(TACOp.FUNC_END, "", "", "end_func_clobber"),
            TACInstruction(TACOp.FUNC_BEGIN, "Integer", "", "func_main", data_type="Integer"),
            TACInstruction(TACOp.ASSIGN, "1", "", "g", data_type="Integer"),
            TACInstruction(TACOp.CALL, "clobber", "0", ""),
            TACInstruction(TACOp.RETURN, "g"),
            TACInstruction(TACOp.FUNC_END, "", "", "end_func_main"),
        ]
        opt = optimize_tac(_make_tac_program(instrs))
        # g was invalidated by call clobber, so return must still read g.
        self.assertIn("return g", opt.format_tac())


class TestDeadCodeElimination(unittest.TestCase):
    def test_removes_dead_locals_overwrites_and_unreachable_code(self) -> None:
        instrs = [
            TACInstruction(TACOp.FUNC_BEGIN, "Integer", "", "func_dce", data_type="Integer"),
            TACInstruction(TACOp.DECLARE, "Integer", "", "dead", data_type="Integer"),
            TACInstruction(TACOp.MUL, "3", "4", "t0", data_type="Integer"),
            TACInstruction(TACOp.ASSIGN, "t0", "", "dead", data_type="Integer"),
            TACInstruction(TACOp.DECLARE, "Integer", "", "x", data_type="Integer"),
            TACInstruction(TACOp.ASSIGN, "10", "", "x", data_type="Integer"),
            TACInstruction(TACOp.ASSIGN, "20", "", "x", data_type="Integer"),
            TACInstruction(TACOp.RETURN, "x"),
            TACInstruction(TACOp.ASSIGN, "999", "", "x", data_type="Integer"),
            TACInstruction(TACOp.FUNC_END, "", "", "end_func_dce"),
        ]
        opt = optimize_tac(_make_tac_program(instrs))
        text = opt.format_tac()
        self.assertNotIn("dead", text)
        self.assertNotIn("x = 10", text)
        self.assertNotIn("999", text)
        self.assertIn("return 20", text)
        self.assertGreater(opt.stats.dead_code_removed, 0)
        self.assertGreater(opt.stats.unreachable_removed, 0)

    def test_preserves_side_effects_and_global_stores(self) -> None:
        source = """
        Integer shared = 0;
        Array<Integer> buf[2];
        function touch(Integer v): Void {
            shared = v;
            buf[0] = v;
        }
        """
        tac = _compile_to_tac(source)
        opt = optimize_tac(tac)
        text = opt.format_tac()
        self.assertIn("shared = v", text)
        self.assertIn("buf[0] = v", text)


class TestLICM(unittest.TestCase):
    def test_hoists_invariants_out_of_nested_loops(self) -> None:
        source = """
        function compute(Integer base, Integer limit): Integer {
            Integer sum = 0;
            for (Integer i = limit; i > 0; i = i - 1) {
                for (Integer j = limit; j > 0; j = j - 1) {
                    Integer stride = base * 3 - 5;
                    sum = sum - -stride;
                }
            }
            return sum;
        }
        """
        tac = _compile_to_tac(source)
        opt = optimize_tac(tac)
        lines = opt.format_tac().splitlines()
        l0_idx = next(i for i, line in enumerate(lines) if line.startswith("L0:"))
        stride_idx = next(i for i, line in enumerate(lines) if "stride =" in line)
        self.assertLess(stride_idx, l0_idx)
        self.assertGreater(opt.stats.licm_hoisted, 0)
        self.assertEqual(
            _eval_simple_tac(tac.instructions, "func_compute", {"base": 6, "limit": 4}),
            _eval_simple_tac(opt.instructions, "func_compute", {"base": 6, "limit": 4}),
        )

    def test_creates_preheader_when_header_has_multiple_external_preds(self) -> None:
        instrs = [
            TACInstruction(TACOp.FUNC_BEGIN, "Integer", "", "func_multi", data_type="Integer"),
            TACInstruction(TACOp.RECEIVE, "Integer", "", "a", data_type="Integer"),
            TACInstruction(TACOp.RECEIVE, "Integer", "", "n", data_type="Integer"),
            TACInstruction(TACOp.GT, "a", "0", "t0", data_type="Boolean"),
            TACInstruction(TACOp.IF_FALSE, "t0", "", "L_loop"),
            TACInstruction(TACOp.ASSIGN, "1", "", "t1", data_type="Integer"),
            TACInstruction(TACOp.GOTO, "", "", "L_loop"),
            TACInstruction(TACOp.LABEL, "", "", "L_loop"),
            TACInstruction(TACOp.MUL, "a", "4", "t2", data_type="Integer"),
            TACInstruction(TACOp.SUB, "n", "1", "t3", data_type="Integer"),
            TACInstruction(TACOp.ASSIGN, "t3", "", "n", data_type="Integer"),
            TACInstruction(TACOp.GT, "n", "0", "t4", data_type="Boolean"),
            TACInstruction(TACOp.IF_TRUE, "t4", "", "L_loop"),
            TACInstruction(TACOp.RETURN, "t2"),
            TACInstruction(TACOp.FUNC_END, "", "", "end_func_multi"),
        ]
        opt = optimize_tac(_make_tac_program(instrs))
        self.assertTrue(opt.verification.is_valid)
        lines = opt.format_tac().splitlines()
        loop_idx = next(i for i, line in enumerate(lines) if line.startswith("L_loop:"))
        hoisted_idx = next(i for i, line in enumerate(lines) if "t2 = a * 4" in line)
        self.assertLess(hoisted_idx, loop_idx)
        # Verify external jump was redirected to a preheader label.
        self.assertTrue(any("goto L0" in line for line in lines))

    def test_does_not_hoist_unsafe_non_constant_division(self) -> None:
        source = """
        function safeDiv(Integer a, Integer b, Integer n): Integer {
            Integer acc = 0;
            while (n > 0) {
                Integer q = a / b;
                acc = acc - -q;
                n = n - 1;
            }
            return acc;
        }
        """
        tac = _compile_to_tac(source)
        opt = optimize_tac(tac)
        lines = opt.format_tac().splitlines()
        l0_idx = next(i for i, line in enumerate(lines) if line.startswith("L0:"))
        div_idx = next(i for i, line in enumerate(lines) if "a / b" in line)
        self.assertGreater(div_idx, l0_idx)


class TestSamplesDiffAndCLI(unittest.TestCase):
    def test_week08_sample_semantic_equivalence_and_diff(self) -> None:
        source = (ROOT / "samples" / "valid" / "week08_optimization.zara").read_text(encoding="utf-8")
        tac = _compile_to_tac(source)
        opt = optimize_tac(tac)

        self.assertTrue(opt.verification.is_valid)
        self.assertLess(opt.stats.after_count, opt.stats.before_count)
        self.assertGreater(opt.stats.constant_folds, 0)
        self.assertGreater(opt.stats.dead_code_removed, 0)
        self.assertGreater(opt.stats.unreachable_removed, 0)
        self.assertGreater(opt.stats.licm_hoisted, 0)

        diff = opt.format_diff()
        self.assertIn("--- before (Week 7 TAC)", diff)
        self.assertIn("+++ after (Week 8 Optimized TAC)", diff)
        self.assertIn("-", diff)
        self.assertIn("+", diff)

        before_res, before_arr = _eval_simple_tac(
            tac.instructions, "func_computeWithOptimizations", {"base": 8, "factor": 3}
        )
        after_res, after_arr = _eval_simple_tac(
            opt.instructions, "func_computeWithOptimizations", {"base": 8, "factor": 3}
        )
        self.assertEqual(before_res, 118)
        self.assertEqual(before_res, after_res)
        self.assertEqual(before_arr, after_arr)

    def test_all_valid_samples_optimize_and_verify(self) -> None:
        for sample_path in VALID_SAMPLES:
            with self.subTest(sample=sample_path.name):
                tac = _compile_to_tac(sample_path.read_text(encoding="utf-8"))
                opt = optimize_tac(tac, verify=True)
                self.assertTrue(opt.verification.is_valid, opt.verification.errors)
                self.assertLessEqual(opt.stats.after_count, opt.stats.before_count)

    def test_week08_cli_and_demo_modes(self) -> None:
        sample = str(ROOT / "samples" / "valid" / "week08_optimization.zara")

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli_main(["week8", sample, "--blocks"])
        out = buf.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("Basic Blocks & Natural Loops", out)
        self.assertIn("Applied Optimizations", out)
        self.assertIn("Before / After TAC Diff", out)
        self.assertIn("Verification Status: VALID", out)

        buf2 = io.StringIO()
        with contextlib.redirect_stdout(buf2):
            code2 = week08_main([sample, "--opt-only"])
        out2 = buf2.getvalue()
        self.assertEqual(code2, 0)
        self.assertNotIn("Before / After TAC Diff", out2)
        self.assertIn("Optimized Three-Address Code (TAC)", out2)

    def test_week08_demo_handles_invalid_file(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = week08_main([str(INVALID_SAMPLE)])
        self.assertEqual(code, 1)
        self.assertIn("Semantic errors found", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
