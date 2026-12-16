"""Unit and sample integration tests for the Week 4 bottom-up Shift-Reduce parser."""

from __future__ import annotations

from pathlib import Path
import unittest

from src.bottom_up_parser import (
    BottomUpParseError,
    ShiftReduceParser,
    format_trace,
    parse_source_bottom_up,
)
from src.lexer import tokenize
from src.main import main as cli_main
from src.parser import (
    AssignExpr,
    BinaryExpr,
    DoWhileStmt,
    ForStmt,
    FunctionDecl,
    IdentifierExpr,
    IfStmt,
    LiteralExpr,
    parse_source,
)
from src.symbol_table import SymbolTable
from src.week04_demo import run_demo

ROOT_DIR = Path(__file__).resolve().parent.parent
VALID_WEEK01 = ROOT_DIR / "samples" / "valid" / "week01_symbols.zara"
VALID_WEEK02 = ROOT_DIR / "samples" / "valid" / "week02_lexer.zara"
VALID_WEEK03 = ROOT_DIR / "samples" / "valid" / "week03_parser.zara"
VALID_WEEK04 = ROOT_DIR / "samples" / "valid" / "week04_bottom_up.zara"
INVALID_WEEK04 = ROOT_DIR / "samples" / "invalid" / "week04_bottom_up_errors.zara"


class TestBottomUpExpressions(unittest.TestCase):
    def _parse_expr(self, text: str):
        parser = ShiftReduceParser(tokenize(text), source=text)
        expr = parser.parse_expression()
        return expr, parser.trace

    def test_precedence_and_trace_actions(self) -> None:
        expr, trace = self._parse_expr("a = b == c > d - e * f / g")
        self.assertIsInstance(expr, AssignExpr)
        eq = expr.value
        self.assertEqual((type(eq), eq.operator), (BinaryExpr, "=="))
        gt = eq.right
        self.assertEqual((type(gt), gt.operator), (BinaryExpr, ">"))
        sub = gt.right
        self.assertEqual((type(sub), sub.operator), (BinaryExpr, "-"))
        div = sub.right
        self.assertEqual((type(div), div.operator), (BinaryExpr, "/"))
        self.assertEqual((type(div.left), div.left.operator), (BinaryExpr, "*"))

        actions = {step.action for step in trace}
        self.assertEqual(actions, {"SHIFT", "REDUCE", "ACCEPT"})
        self.assertEqual(trace[-1].action, "ACCEPT")

        rendered = format_trace(trace, limit=5)
        self.assertIn("SHIFT", rendered)
        self.assertIn("REDUCE", rendered)

    def test_right_associative_assignment_and_left_associative_sub(self) -> None:
        sub, _ = self._parse_expr("10 - 3 - 2")
        self.assertIsInstance(sub.left, BinaryExpr)
        self.assertEqual(sub.right, LiteralExpr(2, "Integer", line=1, column=10))

        assign, _ = self._parse_expr("a = b = 5")
        self.assertIsInstance(assign.value, AssignExpr)
        self.assertEqual(assign.value.target, IdentifierExpr("b", line=1, column=5))

    def test_postfix_chains_unary_and_equivalence(self) -> None:
        for text in (
            "-obj.items[0].compute(-x, (1 - 2))",
            "a - -b",
            "--a",
            "new Box(1, 2).scale(3)",
        ):
            with self.subTest(expr=text):
                bu, _ = self._parse_expr(text)
                td = parse_source(f"{text};").body[0].expression
                self.assertEqual(bu, td)


class TestBottomUpControlFlowAndConflicts(unittest.TestCase):
    def test_dangling_else_shift_preference(self) -> None:
        src = "if (a > 0)\n    if (b > 0) x = 1;\n    else x = 2;\n"
        prog, trace = parse_source_bottom_up(src)
        outer = prog.body[0]
        self.assertIsInstance(outer, IfStmt)
        self.assertIsNone(outer.else_branch)
        self.assertIsNotNone(outer.then_branch.else_branch)

        # Verify that 'ELSE' was shifted while 'IF LPAREN Expr RPAREN Stmt' was on the stack
        else_shifts = [
            s for s in trace if s.action == "SHIFT" and s.lookahead.startswith("ELSE")
        ]
        self.assertEqual(len(else_shifts), 1)
        self.assertTrue(else_shifts[0].stack.endswith("IF LPAREN Expr RPAREN Stmt"))

    def test_loops_and_ast_equivalence_with_top_down(self) -> None:
        src = VALID_WEEK04.read_text(encoding="utf-8")
        sym_bu = SymbolTable()
        sym_td = SymbolTable()
        prog_bu, trace = parse_source_bottom_up(src, symbol_table=sym_bu)
        prog_td = parse_source(src, symbol_table=sym_td)

        self.assertEqual(prog_bu, prog_td)
        self.assertEqual(sym_bu.all_symbols(), sym_td.all_symbols())
        self.assertEqual(trace[-1].action, "ACCEPT")
        self.assertEqual(len(prog_bu.body), 6)
        self.assertIsInstance(prog_bu.body[4], FunctionDecl)

        main_fn = prog_bu.body[5]
        self.assertIsInstance(main_fn.body.statements[5], IfStmt)
        self.assertIsInstance(main_fn.body.statements[6], ForStmt)
        self.assertIsInstance(main_fn.body.statements[7], DoWhileStmt)

    def test_week01_through_week03_samples_and_for_variants(self) -> None:
        for sample_path in (VALID_WEEK01, VALID_WEEK02, VALID_WEEK03):
            with self.subTest(sample=sample_path.name):
                src = sample_path.read_text(encoding="utf-8")
                sym_bu = SymbolTable()
                sym_td = SymbolTable()
                prog_bu, _ = parse_source_bottom_up(src, symbol_table=sym_bu)
                prog_td = parse_source(src, symbol_table=sym_td)
                self.assertEqual(prog_bu, prog_td)
                self.assertEqual(sym_bu.all_symbols(), sym_td.all_symbols())

        for header in (
            "for (Integer i = 0; i > 0; i = i - 1) { x = i; }",
            "for (Integer i = 0; i > 0; ) { x = i; }",
            "for (Integer i = 0; ; i = i - 1) { x = i; }",
            "for (Integer i = 0; ; ) { x = i; }",
            "for (; i > 0; i = i - 1) { x = i; }",
            "for (; i > 0; ) { x = i; }",
            "for (; ; i = i - 1) { x = i; }",
            "for (; ; ) { x = 1; }",
        ):
            with self.subTest(header=header):
                prog_bu, _ = parse_source_bottom_up(header)
                self.assertEqual(prog_bu, parse_source(header))

    def test_classes_methods_and_invalid_declarations(self) -> None:
        oop_src = (
            "class Box extends Item {\n"
            "    Integer value;\n"
            "    method getValue(Box other): Box { return other; }\n"
            "}\n"
            "function makeBox(): Box { Box b = new Box(); return b; }\n"
        )
        sym_bu = SymbolTable()
        sym_td = SymbolTable()
        prog_bu, _ = parse_source_bottom_up(oop_src, symbol_table=sym_bu)
        prog_td = parse_source(oop_src, symbol_table=sym_td)
        self.assertEqual(prog_bu, prog_td)
        self.assertEqual(sym_bu.all_symbols(), sym_td.all_symbols())

        for bad_src in (
            "10 = x;",
            "function f(Void x): Void { return; }",
            "Integer x[5];",
            "Void x;",
        ):
            with self.subTest(bad_src=bad_src):
                with self.assertRaises(BottomUpParseError):
                    parse_source_bottom_up(bad_src)

    def test_invalid_sample_and_demo_cli(self) -> None:
        self.assertEqual(run_demo(VALID_WEEK04, max_trace_steps=20), 0)
        self.assertEqual(run_demo(INVALID_WEEK04), 1)
        self.assertEqual(cli_main(["week1", str(VALID_WEEK01)]), 0)
        self.assertEqual(cli_main(["week2", str(VALID_WEEK02)]), 0)
        self.assertEqual(cli_main(["week3", str(VALID_WEEK03)]), 0)
        self.assertEqual(cli_main(["week4", str(VALID_WEEK04), "--limit", "10"]), 0)
        self.assertEqual(cli_main(["week4", str(INVALID_WEEK04)]), 1)


if __name__ == "__main__":
    unittest.main()