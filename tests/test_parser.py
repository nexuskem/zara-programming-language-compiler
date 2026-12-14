"""Unit and sample integration tests for the Week 3 Zara parser."""

from __future__ import annotations

from pathlib import Path
import unittest

from src.lexer import tokenize
from src.parser import (
    ArrayLiteral,
    AssignExpr,
    BinaryExpr,
    BlockStmt,
    CallExpr,
    ClassDecl,
    DoWhileStmt,
    ForStmt,
    FunctionDecl,
    IdentifierExpr,
    IfStmt,
    IndexExpr,
    LiteralExpr,
    MemberExpr,
    MethodDecl,
    NewExpr,
    ParseError,
    Parser,
    Program,
    UnaryExpr,
    VarDecl,
    format_ast,
    format_errors,
    parse_source,
)
from src.symbol_table import SymbolTable
from src.week03_demo import run_demo

ROOT_DIR = Path(__file__).resolve().parent.parent
VALID_WEEK01 = ROOT_DIR / "samples" / "valid" / "week01_symbols.zara"
VALID_WEEK02 = ROOT_DIR / "samples" / "valid" / "week02_lexer.zara"
VALID_WEEK03 = ROOT_DIR / "samples" / "valid" / "week03_parser.zara"
INVALID_WEEK03 = ROOT_DIR / "samples" / "invalid" / "week03_syntax_errors.zara"


class TestExpressions(unittest.TestCase):
    def _expr(self, text: str):
        return Parser(tokenize(text), source=text).parse_expression()

    def test_operator_precedence(self) -> None:
        # = < == < > < - < * /
        expr = self._expr("a = b == c > d - e * f / g")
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

    def test_associativity_and_postfix(self) -> None:
        sub = self._expr("10 - 3 - 2")
        self.assertIsInstance(sub.left, BinaryExpr)
        self.assertEqual(sub.right, LiteralExpr(2, "Integer", line=1, column=10))

        assign = self._expr("a = b = 5")
        self.assertIsInstance(assign.value, AssignExpr)
        self.assertEqual(assign.value.target, IdentifierExpr("b", line=1, column=5))

        call = self._expr("obj.items[0].compute(-x, (1 - 2))")
        self.assertIsInstance(call, CallExpr)
        self.assertIsInstance(call.callee, MemberExpr)
        self.assertIsInstance(call.callee.object_expr, IndexExpr)
        self.assertIsInstance(call.arguments[0], UnaryExpr)
        self.assertIsInstance(call.arguments[1], BinaryExpr)


class TestStatementsAndDeclarations(unittest.TestCase):
    def test_all_variable_types(self) -> None:
        prog = parse_source(
            'Integer count = 10;\nFloat ratio = 2.5;\nString title = "Zara";\n'
            'Array<Integer> scores[5];\nArray<String> names = ["Ada", "Linus"];\n'
            "Stack<Float> history;\n"
        )
        self.assertEqual(len(prog.body), 6)
        self.assertTrue(all(isinstance(n, VarDecl) for n in prog.body))
        self.assertEqual(prog.body[3].array_size, LiteralExpr(5, "Integer", line=4, column=23))
        self.assertIsInstance(prog.body[4].initializer, ArrayLiteral)

    def test_if_dangling_else_and_loops(self) -> None:
        prog = parse_source("if (a > 0)\n    if (b > 0) x = 1;\n    else x = 2;\n")
        outer = prog.body[0]
        self.assertIsInstance(outer, IfStmt)
        self.assertIsNone(outer.else_branch)
        self.assertIsNotNone(outer.then_branch.else_branch)

        loop_prog = parse_source(
            "for (Integer i = 5; i > 0; i = i - 1) {\n"
            "    do { total = total - 1; } while (total > 0);\n"
            "}\n"
        )
        for_stmt = loop_prog.body[0]
        self.assertIsInstance(for_stmt, ForStmt)
        self.assertIsInstance(for_stmt.init, VarDecl)
        self.assertIsInstance(for_stmt.body, BlockStmt)
        self.assertIsInstance(for_stmt.body.statements[0], DoWhileStmt)

    def test_functions_classes_and_symbol_table(self) -> None:
        prog = parse_source(
            "class Box extends Item {\n"
            "    Integer value;\n"
            "    method getValue(): Integer { return this.value; }\n"
            "}\n"
            "function makeBox(): Box {\n"
            "    Box b = new Box();\n"
            "    return b;\n"
            "}\n"
        )
        self.assertIsInstance(prog.body[0], ClassDecl)
        self.assertIsInstance(prog.body[0].members[1], MethodDecl)
        self.assertIsInstance(prog.body[1], FunctionDecl)
        self.assertIsInstance(prog.body[1].body.statements[0].initializer, NewExpr)

        symtab = SymbolTable()
        parse_source(VALID_WEEK01.read_text(encoding="utf-8"), symbol_table=symtab)
        self.assertTrue(symtab.search("totalStudents", scope="global"))
        self.assertTrue(symtab.search("computeScaledScore", scope="global"))
        self.assertTrue(symtab.search("rawScore", scope="computeScaledScore"))


class TestParserErrorsAndSamples(unittest.TestCase):
    def test_syntax_errors_and_invalid_declarations(self) -> None:
        with self.assertRaises(ParseError) as ctx:
            parse_source("Integer x = 5\nInteger y = 6;")
        self.assertEqual(ctx.exception.errors[0].line, 2)

        with self.assertRaises(ParseError):
            parse_source("function f(Void x): Void { return; }")
        with self.assertRaises(ParseError):
            parse_source("Integer x[5];")

    def test_recovery_and_sample_files(self) -> None:
        bad_src = INVALID_WEEK03.read_text(encoding="utf-8")
        parser = Parser(tokenize(bad_src), source=bad_src)
        prog = parser.parse(raise_on_error=False)
        self.assertIsInstance(prog, Program)
        self.assertGreaterEqual(len(parser.errors), 4)
        self.assertIn("[Parser]", format_errors(parser.errors))

        for path in (VALID_WEEK01, VALID_WEEK02, VALID_WEEK03):
            with self.subTest(sample=path.name):
                ast = parse_source(path.read_text(encoding="utf-8"))
                self.assertIn("Program", format_ast(ast))

        self.assertEqual(run_demo(VALID_WEEK03), 0)
        self.assertEqual(run_demo(INVALID_WEEK03), 1)


if __name__ == "__main__":
    unittest.main()
