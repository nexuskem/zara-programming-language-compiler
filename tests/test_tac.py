"""Unit and integration tests for Week 7 Three-Address Code (TAC) generation and verification."""

from __future__ import annotations

import contextlib
import io
from pathlib import Path
import unittest

from src import main as cli_main
from src import week07_demo
from src.tac import (
    TACError,
    TACInstruction,
    TACOp,
    generate_tac_from_source,
    verify_tac,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestTACArithmeticAndContainers(unittest.TestCase):
    def test_arithmetic_precedence_unary_and_chained_assignment(self) -> None:
        tac = generate_tac_from_source(
            """
            function main(): Integer {
                Integer a = 10;
                Integer b = 3;
                Integer c = 2;
                Integer res = a - b * -c;
                a = b = res - 1;
                return a;
            }
            """
        )
        self.assertTrue(tac.verification.is_valid)
        rendered = [i.format() for i in tac.instructions]
        self.assertIn("t0 = -c", rendered)
        self.assertIn("t1 = b * t0", rendered)
        self.assertIn("t2 = a - t1", rendered)
        self.assertIn("res = t2", rendered)
        self.assertIn("t3 = res - 1", rendered)
        self.assertIn("b = t3", rendered)
        self.assertIn("a = b", rendered)

    def test_array_and_stack_lowering(self) -> None:
        tac = generate_tac_from_source(
            """
            Array<String> names = ["Ada", "Grace"];
            Array<Integer> scores[3];
            Stack<Integer> history;

            function main(): Integer {
                Integer idx = 1;
                scores[idx - 1] = 90;
                history.push(scores[0]);
                Integer top = history.peek();
                Integer empty = 0;
                if (history.isEmpty()) {
                    empty = 1;
                }
                Integer popped = history.pop();
                return popped - empty - top;
            }
            """
        )
        self.assertTrue(tac.verification.is_valid)
        ops = [i.op for i in tac.instructions]
        self.assertIn(TACOp.ALLOC_ARRAY, ops)
        self.assertIn(TACOp.ARRAY_STORE, ops)
        self.assertIn(TACOp.ARRAY_LOAD, ops)
        self.assertIn(TACOp.ALLOC_STACK, ops)
        self.assertIn(TACOp.STACK_PUSH, ops)
        self.assertIn(TACOp.STACK_PEEK, ops)
        self.assertIn(TACOp.STACK_EMPTY, ops)
        self.assertIn(TACOp.STACK_POP, ops)

        rendered = [i.format() for i in tac.instructions]
        self.assertIn("history = alloc_stack Integer", rendered)
        self.assertIn("stack_push history, t2", rendered)
        self.assertIn("t3 = stack_peek history", rendered)
        self.assertIn("t4 = stack_empty history", rendered)
        self.assertIn("t5 = stack_pop history", rendered)


class TestTACControlFlowAndSubprograms(unittest.TestCase):
    def test_if_else_while_do_while_and_for_lowering(self) -> None:
        tac = generate_tac_from_source(
            """
            function main(): Integer {
                Integer n = 3;
                if (n > 1) {
                    n = n - 1;
                } else {
                    n = 0;
                }
                while (n > 0) {
                    n = n - 1;
                }
                do {
                    n = n - 1;
                } while (n > 0);
                for (Integer i = 2; i > 0; i = i - 1) {
                    n = n - i;
                }
                return n;
            }
            """
        )
        self.assertTrue(tac.verification.is_valid)
        self.assertEqual(len(tac.verification.errors), 0)
        self.assertGreaterEqual(len(tac.verification.jump_targets), 6)
        self.assertTrue(all(rec.verified for rec in tac.verification.jump_targets))

        rendered = "\n".join(i.format() for i in tac.instructions)
        self.assertIn("ifFalse t0 goto L0", rendered)
        self.assertIn("goto L1", rendered)
        self.assertIn("ifFalse t2 goto L3", rendered)
        self.assertIn("goto L2", rendered)
        self.assertIn("if t5 goto L4", rendered)
        self.assertIn("ifFalse t6 goto L7", rendered)
        self.assertIn("goto L6", rendered)

    def test_nested_calls_void_subprogram_and_class_methods(self) -> None:
        tac = generate_tac_from_source(
            """
            function mulSub(Integer a, Integer b): Integer {
                return a * b - 1;
            }
            function ping(String msg): Void {
                String copy = msg;
            }
            class Box {
                Integer value;
                method setVal(Integer v): Void {
                    this.value = v;
                }
                method getVal(): Integer {
                    return this.value;
                }
            }
            class NamedBox extends Box {
                method doubleVal(): Integer {
                    return this.getVal() * 2;
                }
            }
            function main(): Integer {
                ping("GO");
                NamedBox box = new NamedBox();
                box.setVal(mulSub(mulSub(2, 3), 4));
                return box.doubleVal();
            }
            """
        )
        self.assertTrue(tac.verification.is_valid)
        sub_labels = {s.entry_label for s in tac.subprograms}
        self.assertEqual(
            sub_labels,
            {
                "func_mulSub",
                "func_ping",
                "method_Box_setVal",
                "method_Box_getVal",
                "method_NamedBox_doubleVal",
                "func_main",
            },
        )
        rendered = [i.format() for i in tac.instructions]
        self.assertIn("call ping, 1", rendered)
        self.assertIn("t5 = new NamedBox, 0", rendered)
        self.assertIn("call_method box, setVal, 1", rendered)
        self.assertIn("t8 = call_method box, doubleVal, 0", rendered)

    def test_shadowed_local_variable_is_disambiguated(self) -> None:
        tac = generate_tac_from_source(
            """
            function main(): Integer {
                Integer x = 10;
                if (x > 5) {
                    Integer x = 20;
                    x = x - 1;
                }
                return x;
            }
            """
        )
        self.assertTrue(tac.verification.is_valid)
        decls = [i.result for i in tac.instructions if i.op == TACOp.DECLARE]
        self.assertEqual(decls, ["x", "x$1"])
        ret_instr = next(i for i in tac.instructions if i.op == TACOp.RETURN)
        self.assertEqual(ret_instr.arg1, "x")


class TestTACVerification(unittest.TestCase):
    def test_verify_catches_undefined_label_duplicate_label_and_bad_params(self) -> None:
        bad_instrs = (
            TACInstruction(TACOp.FUNC_BEGIN, arg1="Integer", result="func_a"),
            TACInstruction(TACOp.LABEL, result="L0"),
            TACInstruction(TACOp.LABEL, result="L0"),
            TACInstruction(TACOp.GOTO, result="L99"),
            TACInstruction(TACOp.CALL, arg1="helper", arg2="2", result="t0"),
            TACInstruction(TACOp.FUNC_END, result="end_func_a"),
        )
        result = verify_tac(bad_instrs)
        self.assertFalse(result.is_valid)
        joined = "\n".join(result.errors)
        self.assertIn("duplicate label 'L0'", joined)
        self.assertIn("undefined label 'L99'", joined)
        self.assertIn("expects 2 param(s), found 0", joined)

    def test_verify_catches_cross_subprogram_jump(self) -> None:
        cross_jump = (
            TACInstruction(TACOp.FUNC_BEGIN, arg1="Void", result="func_a"),
            TACInstruction(TACOp.GOTO, result="L0"),
            TACInstruction(TACOp.FUNC_END, result="end_func_a"),
            TACInstruction(TACOp.FUNC_BEGIN, arg1="Void", result="func_b"),
            TACInstruction(TACOp.LABEL, result="L0"),
            TACInstruction(TACOp.RETURN),
            TACInstruction(TACOp.FUNC_END, result="end_func_b"),
        )
        result = verify_tac(cross_jump)
        self.assertFalse(result.is_valid)
        self.assertIn("crosses subprogram boundary", "\n".join(result.errors))

    def test_generate_raises_on_verification_failure_when_strict(self) -> None:
        # Unchecked helper directly raises TACError when semantic check is disabled on invalid target
        with self.assertRaises(TACError):
            from src.parser import ExprStmt, LiteralExpr, Program
            from src.tac import TACGenerator

            bad_ast = Program(body=(LiteralExpr(literal_type="Integer", value=1),))
            TACGenerator().generate(bad_ast)


class TestTACSamplesAndCLI(unittest.TestCase):
    def test_all_valid_samples_generate_verified_tac(self) -> None:
        valid_files = sorted((REPO_ROOT / "samples" / "valid").glob("*.zara"))
        self.assertGreaterEqual(len(valid_files), 7)
        for sample_path in valid_files:
            with self.subTest(sample=sample_path.name):
                tac = generate_tac_from_source(sample_path.read_text(encoding="utf-8"))
                self.assertTrue(tac.verification.is_valid, msg="\n".join(tac.verification.errors))
                self.assertGreater(len(tac.instructions), 0)
                self.assertIn("Idx | Op", tac.format_quadruples())

    def test_week07_demo_and_cli_integration(self) -> None:
        sample = REPO_ROOT / "samples" / "valid" / "week07_tac.zara"

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cli_main.main(["week7", str(sample), "--quads"])
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        self.assertIn("=== Generated Three-Address Code (TAC) ===", out)
        self.assertIn("=== Quadruple Representation ===", out)
        self.assertIn("=== TAC Verification ===", out)
        self.assertIn("Verification Status: VALID", out)
        self.assertIn("func_scaleScore:", out)
        self.assertIn("method_LabAssessment_totalScore:", out)

        buf_tac_only = io.StringIO()
        with contextlib.redirect_stdout(buf_tac_only):
            rc2 = cli_main.main(["week7", str(sample), "--tac-only"])
        self.assertEqual(rc2, 0)
        out2 = buf_tac_only.getvalue()
        self.assertIn("=== Generated Three-Address Code (TAC) ===", out2)
        self.assertNotIn("=== TAC Verification ===", out2)

    def test_week07_demo_handles_invalid_files(self) -> None:
        for bad_name in (
            "week02_lexical_errors.zara",
            "week03_syntax_errors.zara",
            "week05_semantic_errors.zara",
        ):
            bad_path = REPO_ROOT / "samples" / "invalid" / bad_name
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = week07_demo.run_demo(bad_path)
            self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
