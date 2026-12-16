"""Unit and integration tests for Week 6 Syntax-Directed Translation (SDT)."""

from __future__ import annotations

import contextlib
import io
from pathlib import Path
import unittest

from src import main as cli_main
from src import week06_demo
from src.lexer import Lexer
from src.parser import (
    BinaryExpr,
    DoWhileStmt,
    ForStmt,
    FunctionDecl,
    IfStmt,
    Parser,
    WhileStmt,
)
from src.sdt import (
    SyntaxDirectedTranslator,
    format_instructions,
    format_trace,
    translate_source,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestSDTExpressions(unittest.TestCase):
    def test_arithmetic_precedence_and_unary_place_and_code(self) -> None:
        result = translate_source(
            """
            Integer a = 10;
            Integer b = 3;
            Integer c = 2;
            Integer res = a - b * -c;
            """
        )
        self.assertEqual(
            result.instructions,
            (
                "declare a : Integer",
                "a = 10",
                "declare b : Integer",
                "b = 3",
                "declare c : Integer",
                "c = 2",
                "t0 = -c",
                "t1 = b * t0",
                "t2 = a - t1",
                "declare res : Integer",
                "res = t2",
            ),
        )
        self.assertEqual(result.temp_count, 3)

    def test_chained_assignment_and_translate_expr(self) -> None:
        tokens = Lexer("a = b = 10 - 2 * 3").tokenize()
        expr = Parser(tokens).parse_expression()
        self.assertIsNotNone(expr)
        assert expr is not None

        attr = SyntaxDirectedTranslator().translate_expr(expr)
        self.assertEqual(attr.place, "a")
        self.assertEqual(
            attr.code,
            (
                "t0 = 2 * 3",
                "t1 = 10 - t0",
                "b = t1",
                "a = b",
            ),
        )

    def test_arrays_members_and_new_expr(self) -> None:
        result = translate_source(
            """
            Array<String> names = ["Brian", "Mercy"];
            Array<Integer> scores[4];
            Integer idx = 2;
            scores[idx - 1] = 85;
            Integer first = scores[0];
            """
        )
        self.assertIn("t0 = alloc_array 2", result.instructions)
        self.assertIn('t0[0] = "Brian"', result.instructions)
        self.assertIn('t0[1] = "Mercy"', result.instructions)
        self.assertIn("scores = alloc_array 4", result.instructions)
        self.assertIn("t1 = idx - 1", result.instructions)
        self.assertIn("scores[t1] = 85", result.instructions)
        self.assertIn("t2 = scores[0]", result.instructions)
        self.assertIn("first = t2", result.instructions)


class TestSDTControlFlowAndLoops(unittest.TestCase):
    def test_if_and_if_else_labels_and_jumps(self) -> None:
        result = translate_source(
            """
            Integer x = 10;
            Integer y = 0;
            if (x > 5) {
                y = 1;
            }
            if (y == 1) {
                x = 20;
            } else {
                x = 30;
            }
            """
        )
        if_stmts = [n for n in result.program.body if isinstance(n, IfStmt)]
        self.assertEqual(len(if_stmts), 2)

        first_attr = result.node_attributes[id(if_stmts[0])]
        self.assertEqual(first_attr.labels, {"next": "L0"})
        self.assertIn("ifFalse t0 goto L0", first_attr.code)
        self.assertEqual(first_attr.code[-1], "L0:")

        second_attr = result.node_attributes[id(if_stmts[1])]
        self.assertEqual(second_attr.labels, {"false": "L1", "next": "L2"})
        self.assertIn("ifFalse t1 goto L1", second_attr.code)
        self.assertIn("goto L2", second_attr.code)
        self.assertIn("L1:", second_attr.code)
        self.assertEqual(second_attr.code[-1], "L2:")

    def test_while_do_while_and_for_loops(self) -> None:
        result = translate_source(
            """
            Integer n = 3;
            while (n > 0) {
                n = n - 1;
            }
            do {
                n = n - 1;
            } while (n > 0);
            for (Integer i = 2; i > 0; i = i - 1) {
                n = n - i;
            }
            """
        )
        while_node = next(n for n in result.program.body if isinstance(n, WhileStmt))
        do_node = next(n for n in result.program.body if isinstance(n, DoWhileStmt))
        for_node = next(n for n in result.program.body if isinstance(n, ForStmt))

        while_attr = result.node_attributes[id(while_node)]
        self.assertEqual(while_attr.labels, {"begin": "L0", "next": "L1"})
        self.assertEqual(while_attr.code[0], "L0:")
        self.assertIn("ifFalse t0 goto L1", while_attr.code)
        self.assertIn("goto L0", while_attr.code)
        self.assertEqual(while_attr.code[-1], "L1:")

        do_attr = result.node_attributes[id(do_node)]
        self.assertEqual(do_attr.labels, {"begin": "L2", "cond": "L3", "next": "L4"})
        self.assertEqual(do_attr.code[0], "L2:")
        self.assertIn("L3:", do_attr.code)
        self.assertIn("if t3 goto L2", do_attr.code)
        self.assertEqual(do_attr.code[-1], "L4:")

        for_attr = result.node_attributes[id(for_node)]
        self.assertEqual(for_attr.labels, {"cond": "L5", "next": "L6"})
        self.assertEqual(for_attr.code[:2], ("declare i : Integer", "i = 2"))
        self.assertIn("L5:", for_attr.code)
        self.assertIn("ifFalse t4 goto L6", for_attr.code)
        self.assertIn("goto L5", for_attr.code)
        self.assertEqual(for_attr.code[-1], "L6:")

    def test_for_loop_without_optional_clauses(self) -> None:
        result = translate_source(
            """
            Integer x = 1;
            for (; ;) {
                x = 0;
            }
            """
        )
        self.assertEqual(
            result.instructions,
            (
                "declare x : Integer",
                "x = 1",
                "L0:",
                "x = 0",
                "goto L0",
                "L1:",
            ),
        )


class TestSDTSubprogramsAndClasses(unittest.TestCase):
    def test_functions_void_and_nested_calls(self) -> None:
        result = translate_source(
            """
            function addMul(Integer a, Integer b): Integer {
                return a * b - 1;
            }
            function notify(String msg): Void {
                String copy = msg;
            }
            function main(): Integer {
                notify("START");
                Integer ans = addMul(addMul(2, 3), 4 - 1);
                return ans;
            }
            """
        )
        fn_nodes = [n for n in result.program.body if isinstance(n, FunctionDecl)]
        self.assertEqual(len(fn_nodes), 3)
        self.assertEqual(
            result.node_attributes[id(fn_nodes[0])].labels,
            {"entry": "func_addMul", "exit": "end_func_addMul"},
        )
        self.assertIn("call notify, 1", result.instructions)
        self.assertNotIn("= call notify", "\n".join(result.instructions))
        self.assertIn("end_func_notify:", result.instructions)

        notify_idx = result.instructions.index("end_func_notify:")
        self.assertEqual(result.instructions[notify_idx - 1], "return")

        self.assertIn("t2 = call addMul, 2", result.instructions)
        self.assertIn("t3 = 4 - 1", result.instructions)
        self.assertIn("param t2", result.instructions)
        self.assertIn("param t3", result.instructions)
        self.assertIn("t4 = call addMul, 2", result.instructions)

    def test_stack_and_class_method_translation(self) -> None:
        result = translate_source(
            """
            Stack<Integer> st;
            class Counter {
                Integer value;
                method bump(Integer delta): Integer {
                    this.value = this.value - -delta;
                    return this.value;
                }
                method reset(): Void {
                    this.value = 0;
                }
            }
            function main(): Integer {
                Counter c = new Counter();
                Integer next = c.bump(5);
                c.reset();
                st.push(next);
                Integer popped = st.pop();
                Integer empty = st.isEmpty();
                return popped;
            }
            """
        )
        instr_text = "\n".join(result.instructions)
        self.assertIn("class Counter:", instr_text)
        self.assertIn("method_Counter_bump:", instr_text)
        self.assertIn("end_method_Counter_bump:", instr_text)
        self.assertIn("t4 = new Counter, 0", instr_text)
        self.assertIn("t5 = call_method c, bump, 1", instr_text)
        self.assertIn("call_method c, reset, 0", instr_text)
        self.assertIn("call_method st, push, 1", instr_text)
        self.assertIn("t6 = call_method st, pop, 0", instr_text)
        self.assertIn("t7 = call_method st, isEmpty, 0", instr_text)

        fn_main = next(n for n in result.program.body if isinstance(n, FunctionDecl) and n.name == "main")
        empty_decl = fn_main.body.statements[-2]
        self.assertEqual(result.node_attributes[id(empty_decl.initializer)].data_type, "Boolean")

    def test_boolean_comparison_type_matches_week5_spec(self) -> None:
        result = translate_source(
            """
            Integer a = 5;
            Integer b = 2;
            if (a > b) {
                a = b;
            }
            """
        )
        if_node = next(n for n in result.program.body if isinstance(n, IfStmt))
        self.assertIsInstance(if_node.condition, BinaryExpr)
        self.assertEqual(result.node_attributes[id(if_node.condition)].data_type, "Boolean")

    def test_scope_shadowing_resolves_inner_type(self) -> None:
        result = translate_source(
            """
            Integer value = 10;
            function demo(Float value): Float {
                return value * 2;
            }
            """
        )
        fn_node = result.program.body[1]
        assert isinstance(fn_node, FunctionDecl)
        ret_stmt = fn_node.body.statements[0]
        ret_attr = result.node_attributes[id(ret_stmt)]
        self.assertEqual(ret_attr.data_type, "Float")


class TestSDTTraceSamplesAndCLI(unittest.TestCase):
    def test_trace_and_formatting(self) -> None:
        result = translate_source("Integer x = 2 * 3;")
        self.assertGreaterEqual(len(result.trace), 4)
        self.assertEqual(result.trace[-1].node_kind, "Program")
        self.assertEqual(result.trace[-1].step_no, len(result.trace))

        trace_text = format_trace(result.trace)
        self.assertIn("BinaryExpr", trace_text)
        self.assertIn("emit: t0 = 2 * 3", trace_text)

        code_text = format_instructions(result.instructions)
        self.assertIn("    t0 = 2 * 3", code_text)
        self.assertIn("    x = t0", code_text)

    def test_all_valid_samples_translate_without_error(self) -> None:
        valid_files = sorted((REPO_ROOT / "samples" / "valid").glob("*.zara"))
        self.assertGreaterEqual(len(valid_files), 4)
        for sample_path in valid_files:
            with self.subTest(sample=sample_path.name):
                result = translate_source(sample_path.read_text(encoding="utf-8"))
                self.assertGreater(len(result.instructions), 0)
                self.assertGreater(len(result.trace), 0)

    def test_week06_demo_and_cli_integration(self) -> None:
        sample = REPO_ROOT / "samples" / "valid" / "week06_sdt.zara"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli_main.main(["week6", str(sample)])
        self.assertEqual(code, 0)
        out = buf.getvalue()
        self.assertIn("=== SDT Step-by-Step Attribute Trace ===", out)
        self.assertIn("=== Generated Intermediate Instructions ===", out)
        self.assertIn("func_computeWeighted:", out)

        buf_no_trace = io.StringIO()
        with contextlib.redirect_stdout(buf_no_trace):
            code2 = cli_main.main(["week6", str(sample), "--code-only"])
        self.assertEqual(code2, 0)
        out2 = buf_no_trace.getvalue()
        self.assertNotIn("=== SDT Step-by-Step Attribute Trace ===", out2)
        self.assertIn("=== Generated Intermediate Instructions ===", out2)

    def test_week06_demo_handles_invalid_files(self) -> None:
        for bad_name in (
            "week02_lexical_errors.zara",
            "week03_syntax_errors.zara",
            "week05_semantic_errors.zara",
        ):
            bad_path = REPO_ROOT / "samples" / "invalid" / bad_name
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = week06_demo.run_demo(bad_path)
            self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
