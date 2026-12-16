import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from parser import Parser, ParseError, parse
from lexer import LexError


def expr(src):
    """Parse `let r = <src>;` and return the expression's s-expression."""
    return parse(f"let r = {src};").children[0].children[0].sexpr()


class Arithmetic(unittest.TestCase):
    def test_precedence(self):
        self.assertEqual(expr("1 + 2 * 3"), "(BinOp(+) Num(1) (BinOp(*) Num(2) Num(3)))")

    def test_left_assoc(self):
        self.assertEqual(expr("8 - 4 - 2"), "(BinOp(-) (BinOp(-) Num(8) Num(4)) Num(2))")

    def test_parentheses(self):
        self.assertEqual(expr("(1 + 2) * 3"), "(BinOp(*) (BinOp(+) Num(1) Num(2)) Num(3))")

    def test_unary_binds_tighter_than_mul(self):
        self.assertEqual(expr("-a * b"), "(BinOp(*) (Unary(-) Id(a)) Id(b))")

    def test_logic_lower_than_comparison(self):
        self.assertEqual(expr("a < b && c"), "(BinOp(&&) (BinOp(<) Id(a) Id(b)) Id(c))")


class Statements(unittest.TestCase):
    def test_if_else(self):
        t = parse("if (a) print 1; else print 2;")
        self.assertEqual(t.children[0].kind, "If")
        self.assertEqual(len(t.children[0].children), 3)

    def test_while(self):
        t = parse("while (a < 3) { a = a + 1; }")
        self.assertEqual(t.children[0].kind, "While")

    def test_dangling_else_binds_to_inner_if(self):
        t = parse("if (a) if (b) print 1; else print 2;")
        outer = t.children[0]
        self.assertEqual(len(outer.children), 2)             # outer if has NO else
        self.assertEqual(len(outer.children[1].children), 3)  # inner if owns the else

    def test_empty_program(self):
        self.assertEqual(parse("").kind, "Program")


class Errors(unittest.TestCase):
    def test_missing_semicolon(self):
        with self.assertRaises(ParseError):
            parse("let x = 1 print x;")

    def test_unbalanced_paren(self):
        with self.assertRaises(ParseError):
            parse("let x = (1 + 2;")

    def test_nonassoc(self):
        with self.assertRaises(ParseError):
            parse("let x = 1 < 2 < 3;")

    def test_lex_error(self):
        with self.assertRaises(LexError):
            parse("let x = 3 @ 4;")


class Table(unittest.TestCase):
    def test_conflicts_exist_without_precedence(self):
        self.assertGreater(len(Parser(False).table.conflicts), 0)

    def test_every_conflict_is_shift_reduce(self):
        kinds = {c.kind for c in Parser(True).table.conflicts}
        self.assertEqual(kinds, {"shift/reduce"})

    def test_trace_ends_with_accept(self):
        p = Parser(); p.parse("print 1 + 2;")
        self.assertEqual(p.steps[-1].action, "accept")


if __name__ == "__main__":
    unittest.main()
