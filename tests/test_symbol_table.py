"""Tests for the Week 1 Zara symbol table."""

from __future__ import annotations

from pathlib import Path
import unittest

from src.symbol_table import (
    DataType,
    DuplicateSymbolError,
    InvalidTypeError,
    ScopeError,
    SymbolKind,
    SymbolNotFoundError,
    SymbolTable,
)
from src.week01_demo import populate_symbol_table_from_source


SAMPLE_FILE = Path(__file__).resolve().parent.parent / "samples" / "valid" / "week01_symbols.zara"


class TestSymbolTableCoreOperations(unittest.TestCase):
    def test_add_and_retrieve_all_five_data_types(self) -> None:
        st = SymbolTable()
        st.add("count", DataType.INTEGER, value=10, line=1)
        st.add("ratio", "Float", value=2.5, line=2)
        st.add("title", "String", value="Zara", line=3)
        st.add("marks", "Array<Integer>", size=5, line=4)
        st.add("history", "Stack", element_type="String", value=[], line=5)

        self.assertEqual(st.retrieve("count").data_type, DataType.INTEGER)
        self.assertEqual(st.retrieve("count").value, 10)
        self.assertEqual(st.retrieve("ratio").data_type, DataType.FLOAT)
        self.assertEqual(st.retrieve("title").data_type, DataType.STRING)

        marks = st.retrieve("marks")
        self.assertEqual(marks.data_type, DataType.ARRAY)
        self.assertEqual(marks.element_type, DataType.INTEGER)
        self.assertEqual(marks.size, 5)
        self.assertEqual(marks.type_display, "Array<Integer>[5]")

        history = st.retrieve("history")
        self.assertEqual(history.data_type, DataType.STACK)
        self.assertEqual(history.element_type, DataType.STRING)
        self.assertEqual(history.type_display, "Stack<String>")

    def test_add_subprogram_with_parameters(self) -> None:
        st = SymbolTable()
        fn = st.add(
            "multiplyAndScale",
            "Float",
            kind=SymbolKind.FUNCTION,
            parameters=[("qty", "Integer"), ("items", "Array<Float>")],
            line=10,
        )

        self.assertTrue(st.search("multiplyAndScale"))
        self.assertEqual(fn.kind, SymbolKind.FUNCTION)
        self.assertEqual(fn.return_type, DataType.FLOAT)
        self.assertEqual(fn.parameters, (("qty", "Integer"), ("items", "Array<Float>")))
        self.assertEqual(fn.type_display, "(Integer, Array<Float>) -> Float")

    def test_subprogram_container_return_types_and_param_validation(self) -> None:
        st = SymbolTable()
        fn = st.add(
            "getScores",
            "Array<Integer>",
            kind=SymbolKind.FUNCTION,
            parameters=[("items", "Stack< String >")],
            return_type="Array<Integer>",
            line=1,
        )
        self.assertEqual(fn.return_type, DataType.ARRAY)
        self.assertEqual(fn.element_type, DataType.INTEGER)
        self.assertEqual(fn.parameters, (("items", "Stack<String>"),))
        self.assertEqual(fn.type_display, "(Stack<String>) -> Array<Integer>")

        updated = st.update(
            "getScores",
            parameters=[("trace", "Array< Float >")],
            return_type="Stack",
            element_type="String",
        )
        self.assertEqual(updated.return_type, DataType.STACK)
        self.assertEqual(updated.element_type, DataType.STRING)
        self.assertEqual(updated.parameters, (("trace", "Array<Float>"),))
        self.assertEqual(updated.type_display, "(Array<Float>) -> Stack<String>")

        with self.assertRaises(InvalidTypeError):
            st.update("getScores", parameters=[("bad", "Boolean")])

        with self.assertRaises(InvalidTypeError):
            st.update("getScores", parameters=[("bad", "Void")])

    def test_update_symbol_fields(self) -> None:
        st = SymbolTable()
        st.add("average", "Float", line=1)
        self.assertFalse(st.retrieve("average").initialized)

        updated = st.update("average", value=88.5, line=7, metadata={"verified": True})
        self.assertTrue(updated.initialized)
        self.assertEqual(updated.value, 88.5)
        self.assertEqual(updated.line, 7)
        self.assertTrue(updated.metadata["verified"])

        cleared = st.update("average", value=None, initialized=False)
        self.assertIsNone(cleared.value)
        self.assertFalse(cleared.initialized)

    def test_search_and_scope_shadowing(self) -> None:
        st = SymbolTable()
        st.add("total", "Integer", value=100, line=1)

        st.enter_scope("subA")
        st.add("localVar", "String", value="inner", line=3)
        st.add("total", "Integer", value=5, line=4)

        self.assertTrue(st.search("localVar"))
        self.assertTrue(st.search("total", current_scope_only=True))
        self.assertEqual(st.retrieve("total").value, 5)
        self.assertEqual(st.retrieve("total", scope="global").value, 100)

        # Updating inside subA should touch the local symbol only.
        st.update("total", value=12)
        self.assertEqual(st.retrieve("total").value, 12)
        self.assertEqual(st.retrieve("total", scope="global").value, 100)

        st.exit_scope()

        self.assertFalse(st.search("localVar"))
        self.assertTrue(st.search("localVar", scope="subA"))
        self.assertEqual(st.retrieve("total").value, 100)

    def test_error_conditions(self) -> None:
        st = SymbolTable()
        st.add("x", "Integer")

        with self.assertRaises(DuplicateSymbolError):
            st.add("x", "Integer")

        with self.assertRaises(SymbolNotFoundError):
            st.retrieve("missing")

        with self.assertRaises(SymbolNotFoundError):
            st.update("missing", value=1)

        with self.assertRaises(InvalidTypeError):
            st.add("badVar", "Boolean")

        with self.assertRaises(InvalidTypeError):
            st.add("voidVar", "Void")

        with self.assertRaises(InvalidTypeError):
            st.add("badArray", "Array<Void>")

        with self.assertRaises(InvalidTypeError):
            st.add("badSize", "Integer", size=4)

        with self.assertRaises(ScopeError):
            st.exit_scope()


class TestWeek01SampleZaraProgram(unittest.TestCase):
    def test_sample_program_symbols_and_scopes(self) -> None:
        source = SAMPLE_FILE.read_text(encoding="utf-8")
        st = populate_symbol_table_from_source(source)

        self.assertEqual(st.retrieve("totalStudents", scope="global").value, 42)
        self.assertEqual(st.retrieve("maxCapacity", scope="global").value, 50)
        self.assertEqual(st.retrieve("passingMark", scope="global").value, 50.5)

        avg_entry = st.retrieve("averageScore", scope="global")
        self.assertTrue(avg_entry.initialized)
        self.assertEqual(avg_entry.value, 74.5)

        self.assertEqual(st.retrieve("courseCode", scope="global").value, "CCS3207")

        scores = st.retrieve("scores", scope="global")
        self.assertEqual(scores.data_type, DataType.ARRAY)
        self.assertEqual(scores.element_type, DataType.INTEGER)
        self.assertEqual(scores.size, 5)

        members = st.retrieve("groupMembers", scope="global")
        self.assertEqual(members.element_type, DataType.STRING)
        self.assertEqual(members.size, 5)

        self.assertEqual(st.retrieve("undoStack", scope="global").type_display, "Stack<Integer>")
        self.assertEqual(st.retrieve("callTrace", scope="global").type_display, "Stack<String>")

        compute_fn = st.retrieve("computeScaledScore", scope="global")
        self.assertEqual(compute_fn.kind, SymbolKind.FUNCTION)
        self.assertEqual(compute_fn.return_type, DataType.FLOAT)
        self.assertEqual(compute_fn.parameters, (("rawScore", "Integer"), ("weight", "Float")))

        self.assertTrue(st.search("rawScore", scope="computeScaledScore"))
        self.assertTrue(st.search("weight", scope="computeScaledScore"))
        self.assertTrue(st.search("scaled", scope="computeScaledScore"))

        # evaluateCohort updates its parameter without changing global totalStudents.
        self.assertEqual(st.retrieve("totalStudents", scope="evaluateCohort").value, 45)
        self.assertEqual(st.retrieve("totalStudents", scope="global").value, 42)

        self.assertFalse(st.search("scaled"))
        self.assertFalse(st.search("latestScore"))


if __name__ == "__main__":
    unittest.main()
