"""Unit and sample integration tests for the Week 5 semantic analyzer."""

from __future__ import annotations

from pathlib import Path
import unittest

from src.main import main as cli_main
from src.semantic_analyzer import (
    SemanticError,
    analyze_program,
    analyze_source,
    format_errors,
)
from src.bottom_up_parser import parse_source_bottom_up
from src.week05_demo import run_demo

ROOT_DIR = Path(__file__).resolve().parent.parent
VALID_WEEK01 = ROOT_DIR / "samples" / "valid" / "week01_symbols.zara"
VALID_WEEK02 = ROOT_DIR / "samples" / "valid" / "week02_lexer.zara"
VALID_WEEK03 = ROOT_DIR / "samples" / "valid" / "week03_parser.zara"
VALID_WEEK04 = ROOT_DIR / "samples" / "valid" / "week04_bottom_up.zara"
VALID_WEEK05 = ROOT_DIR / "samples" / "valid" / "week05_semantics.zara"
INVALID_WEEK05 = ROOT_DIR / "samples" / "invalid" / "week05_semantic_errors.zara"


def analyze(text: str, *, raise_on_error: bool = False):
    return analyze_source(text, raise_on_error=raise_on_error)


def messages(text: str) -> list[str]:
    return [err.message for err in analyze(text).errors]


class TestValidPrograms(unittest.TestCase):
    def test_all_valid_samples_analyze_cleanly(self) -> None:
        for path in (VALID_WEEK01, VALID_WEEK02, VALID_WEEK03, VALID_WEEK04, VALID_WEEK05):
            with self.subTest(sample=path.name):
                result = analyze_source(path.read_text(encoding="utf-8"))
                self.assertEqual(result.errors, ())
                self.assertGreater(len(result.symbols), 0)

    def test_week05_demo_and_cli(self) -> None:
        self.assertEqual(run_demo(VALID_WEEK05), 0)
        self.assertEqual(run_demo(INVALID_WEEK05), 1)
        self.assertEqual(cli_main(["week5", str(VALID_WEEK05)]), 0)
        self.assertEqual(cli_main(["week5", str(INVALID_WEEK05)]), 1)

    def test_result_reports_symbols_and_classes(self) -> None:
        result = analyze(VALID_WEEK05.read_text(encoding="utf-8"))
        self.assertTrue(result.ok)
        names = {sym.name for sym in result.symbols}
        self.assertIn("cohortSize", names)
        self.assertIn("scale", names)
        self.assertIn("record", names)
        self.assertIn("Student", names)
        self.assertIn("Student extends Entity", result.format_classes())
        self.assertIn("Stack<Integer>", result.format_table())

    def test_bottom_up_ast_produces_same_analysis(self) -> None:
        for path in (VALID_WEEK05, INVALID_WEEK05):
            with self.subTest(sample=path.name):
                source = path.read_text(encoding="utf-8")
                program, _ = parse_source_bottom_up(source)
                bottom_up = analyze_program(program, source=source, raise_on_error=False)
                top_down = analyze_source(source, raise_on_error=False)
                self.assertEqual(
                    [err.message for err in bottom_up.errors],
                    [err.message for err in top_down.errors],
                )


class TestDeclarationsAndScopes(unittest.TestCase):
    def test_duplicate_and_undeclared_symbols(self) -> None:
        text = "Integer x = 1;\nInteger x = 2;\ny = x;\n"
        errors = messages(text)
        self.assertTrue(any("already declared" in m and "'x'" in m for m in errors))
        self.assertTrue(any("Undeclared identifier 'y'" in m for m in errors))

    def test_shadowing_in_nested_scopes_is_allowed(self) -> None:
        text = (
            "Integer x = 1;\n"
            "function f(Integer x): Integer {\n"
            "    Integer y = x;\n"
            "    {\n"
            "        Integer x = 2;\n"
            "        y = x;\n"
            "    }\n"
            "    for (Integer i = 0; i > 0; i = i - 1) {\n"
            "        Integer x = i;\n"
            "        y = x;\n"
            "    }\n"
            "    return y;\n"
            "}\n"
        )
        self.assertEqual(analyze(text).errors, ())

    def test_void_variable_and_unknown_type(self) -> None:
        text = "Boolean flag;\nArray<Void> voids;\n"
        errors = messages(text)
        self.assertTrue(any("Unknown type 'Boolean'" in m for m in errors))
        self.assertTrue(any("element type cannot be 'Void'" in m for m in errors))


class TestTypeChecking(unittest.TestCase):
    def test_assignment_and_numeric_promotion(self) -> None:
        text = (
            "Integer i = 1;\n"
            "Float f = i;\n"
            "String s = i;\n"
            "Integer bad = 1.5;\n"
            "f = i;\n"
            "i = f;\n"
            "Float whole = 2;\n"
        )
        errors = messages(text)
        self.assertTrue(any("Cannot initialize 's'" in m for m in errors))
        self.assertTrue(any("Cannot initialize 'bad'" in m for m in errors))
        self.assertTrue(any("Cannot assign Float to Integer" in m for m in errors))
        self.assertEqual(len(errors), 3)

    def test_conditions_must_be_boolean(self) -> None:
        text = (
            "Integer x = 1;\n"
            "if (x) { x = 2; }\n"
            "while (1) { x = 3; }\n"
            "do { x = 4; } while (x - 1);\n"
            "if (x > 0) { x = 5; }\n"
        )
        errors = messages(text)
        self.assertEqual(sum("Condition must be Boolean" in m for m in errors), 3)

    def test_subprogram_argument_validation(self) -> None:
        text = (
            "function combine(Integer a, Float b): Float { return b; }\n"
            "function main(): Integer {\n"
            "    Float good = combine(1, 2.0);\n"
            "    Float missingArg = combine(1);\n"
            "    Float wrongArg = combine(1.0, 2.0);\n"
            "    return 0;\n"
            "}\n"
        )
        errors = messages(text)
        self.assertTrue(any("expects 2 argument(s), got 1" in m for m in errors))
        self.assertTrue(any("Argument 1 of 'combine' expects Integer" in m for m in errors))

    def test_return_validation(self) -> None:
        text = (
            "function noReturn(): Integer { Integer x = 1; }\n"
            "function badValue(): Integer { return \"s\"; }\n"
            "function voidValue(): Void { return 1; }\n"
            "function emptyReturn(): Integer { return; }\n"
            "function good(): Integer { if (1 > 0) { return 1; } else { return 2; } }\n"
        )
        errors = messages(text)
        self.assertTrue(any("may not return a value on all paths" in m for m in errors))
        self.assertTrue(any("returns Integer, got String" in m for m in errors))
        self.assertTrue(any("Void function 'voidValue'" in m for m in errors))
        self.assertTrue(any("must return a value of type Integer" in m for m in errors))
        self.assertEqual(len(errors), 4)

    def test_function_used_as_value_and_not_callable(self) -> None:
        text = (
            "function f(): Integer { return 1; }\n"
            "function main(): Integer { Integer x = f; return x; }\n"
        )
        errors = messages(text)
        self.assertTrue(any("must be called with '()'" in m for m in errors))


class TestArraysAndStacks(unittest.TestCase):
    def test_array_and_stack_type_consistency(self) -> None:
        text = (
            "Array<Integer> nums = [1, 2, 3];\n"
            "Array<Integer> bad = [1, 2.5];\n"
            "Array<Integer> sized[2];\n"
            "Array<Integer> badSize[1.5];\n"
            "Stack<Integer> st;\n"
            "Integer ok = nums[0];\n"
            "Float badIndex = nums[1.5];\n"
            "st.push(1);\n"
            "st.push(2.5);\n"
            "Integer popped = st.pop();\n"
            "String peeked = st.peek();\n"
            "st.isEmpty();\n"
            "nums.push(1);\n"
        )
        errors = messages(text)
        self.assertTrue(any("Cannot initialize 'bad'" in m for m in errors))
        self.assertTrue(any("Array size must be Integer" in m for m in errors))
        self.assertTrue(any("Array index must be Integer" in m for m in errors))
        self.assertTrue(any("Stack<Integer>.push cannot accept Float" in m for m in errors))
        self.assertTrue(any("Cannot initialize 'peeked'" in m for m in errors))
        self.assertTrue(any("Array has no method 'push'" in m for m in errors))
        self.assertEqual(len(errors), 6)

    def test_array_literal_common_numeric_type(self) -> None:
        text = "Array<Float> values = [1, 2.5, 3];\n"
        self.assertEqual(analyze(text).errors, ())

    def test_inconsistent_array_literal(self) -> None:
        text = "Array<String> names = [\"a\", 1];\n"
        errors = messages(text)
        self.assertTrue(any("inconsistent types" in m for m in errors))


class TestClassesAndInheritance(unittest.TestCase):
    def test_inheritance_upcast_and_super(self) -> None:
        text = (
            "class A { Integer id; method get(): Integer { return this.id; } }\n"
            "class B extends A { method getB(): Integer { return this.id; } }\n"
            "class C extends B { method getC(): Integer { return super.id; } }\n"
            "function main(): Integer {\n"
            "    B b = new B();\n"
            "    A a = b;\n"
            "    Integer x = b.get();\n"
            "    Integer y = b.getB();\n"
            "    Integer z = a.get();\n"
            "    C c = new C();\n"
            "    Integer w = c.getC();\n"
            "    return 0;\n"
            "}\n"
        )
        self.assertEqual(analyze(text).errors, ())

    def test_class_errors(self) -> None:
        text = (
            "class A { Integer id; }\n"
            "class B extends A { method m(): Integer { return this.nope; } }\n"
            "class X extends Y { }\n"
            "class P extends Q { }\n"
            "class Q extends P { }\n"
            "function f(): Integer { return this.id; }\n"
            "function g(): Integer { return super.id; }\n"
            "function h(): Integer { A a = new A(); return a.missing; }\n"
            "function i(): Integer { Missing m = new Missing(); return 0; }\n"
        )
        errors = messages(text)
        self.assertTrue(any("has no member 'nope'" in m for m in errors))
        self.assertTrue(any("Unknown superclass 'Y'" in m for m in errors))
        self.assertTrue(any("Inheritance cycle" in m for m in errors))
        self.assertTrue(any("'this' can only be used inside" in m for m in errors))
        self.assertTrue(any("'super' requires a method in a subclass" in m for m in errors))
        self.assertTrue(any("has no member 'missing'" in m for m in errors))
        self.assertTrue(any("Unknown type 'Missing'" in m for m in errors))
        self.assertTrue(any("Unknown class 'Missing'" in m for m in errors))

    def test_duplicate_class_field_and_method_arity(self) -> None:
        text = (
            "class Box {\n"
            "    Integer id;\n"
            "    Integer id;\n"
            "    method put(Integer x): Void { }\n"
            "}\n"
            "function main(): Integer {\n"
            "    Box b = new Box();\n"
            "    b.put();\n"
            "    b.put(1, 2);\n"
            "    return 0;\n"
            "}\n"
        )
        errors = messages(text)
        self.assertTrue(any("already declared in scope 'class:Box'" in m for m in errors))
        self.assertTrue(any("expects 1 argument(s), got 0" in m for m in errors))
        self.assertTrue(any("expects 1 argument(s), got 2" in m for m in errors))


class TestInvalidSample(unittest.TestCase):
    def test_invalid_sample_collects_multiple_errors(self) -> None:
        result = analyze_source(INVALID_WEEK05.read_text(encoding="utf-8"), raise_on_error=False)
        self.assertGreaterEqual(len(result.errors), 15)
        rendered = format_errors(result.errors)
        self.assertIn("[Semantic]", rendered)

    def test_raise_on_error(self) -> None:
        with self.assertRaises(SemanticError) as ctx:
            analyze_source("Integer x = 1;\nInteger x = 2;\n")
        self.assertEqual(len(ctx.exception.errors), 1)

    def test_semantic_error_str(self) -> None:
        result = analyze_source("Unknown value;\n", raise_on_error=False)
        self.assertEqual(str(result.errors[0]).split(": ", 1)[0].startswith("line "), True)


if __name__ == "__main__":
    unittest.main()
