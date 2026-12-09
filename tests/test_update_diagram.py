"""Tests for the README architecture diagram generator."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from scripts import update_diagram


class TestDiagramGenerator(unittest.TestCase):
    def test_repo_diagram_contains_expected_modules_and_edges(self) -> None:
        diagram = update_diagram.build_mermaid_diagram()

        self.assertIn("```mermaid", diagram)
        self.assertIn("flowchart TD", diagram)
        self.assertIn('user -->|"week1, week2"| mod_main', diagram)
        self.assertIn("mod_main --> mod_week01_demo", diagram)
        self.assertIn("mod_main --> mod_week02_demo", diagram)
        self.assertIn("mod_week01_demo --> mod_symbol_table", diagram)
        self.assertIn("mod_week02_demo --> mod_lexer", diagram)
        self.assertIn(
            'click mod_lexer "https://github.com/nexuskem/zara-programming-language-compiler/blob/main/src/lexer.py"',
            diagram,
        )

    def test_nested_packages_and_relative_imports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "src"
            parser_pkg = src / "parser"
            parser_pkg.mkdir(parents=True)

            (src / "__init__.py").write_text("", encoding="utf-8")
            (parser_pkg / "__init__.py").write_text("", encoding="utf-8")
            (src / "lexer.py").write_text("class Lexer:\n    pass\n", encoding="utf-8")
            (parser_pkg / "ast_nodes.py").write_text("class Node:\n    pass\n", encoding="utf-8")
            (parser_pkg / "rd_parser.py").write_text(
                "from . import ast_nodes\nfrom ..lexer import Lexer\n",
                encoding="utf-8",
            )
            (src / "main.py").write_text(
                "import argparse\n"
                "from src.parser import rd_parser\n"
                "def build():\n"
                "    p = argparse.ArgumentParser()\n"
                "    sub = p.add_subparsers()\n"
                "    sub.add_parser('week3')\n",
                encoding="utf-8",
            )

            diagram = update_diagram.build_mermaid_diagram(root_dir=root, src_dir=src)
            self.assertIn('user -->|"week3"| mod_main', diagram)
            self.assertIn("mod_main --> mod_parser_rd_parser", diagram)
            self.assertIn("mod_parser_rd_parser --> mod_parser_ast_nodes", diagram)
            self.assertIn("mod_parser_rd_parser --> mod_lexer", diagram)
            self.assertIn("[src/parser/rd_parser.py]", diagram)

    def test_update_readme_and_check_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            readme = Path(tmp) / "README.md"
            readme.write_text(
                "# Title\n\n"
                "![img](https://gitdiagram.com/nexuskem/zara-programming-language-compiler/diagram.png?v=old123)\n\n"
                f"{update_diagram.START_MARKER}\nold\n{update_diagram.END_MARKER}\n",
                encoding="utf-8",
            )

            self.assertTrue(update_diagram.update_readme(readme_path=readme, check_only=True))
            self.assertTrue(update_diagram.update_readme(readme_path=readme, check_only=False))
            self.assertFalse(update_diagram.update_readme(readme_path=readme, check_only=True))

            content = readme.read_text(encoding="utf-8")
            self.assertIn("flowchart TD", content)
            self.assertNotIn("?v=old123", content)

    def test_missing_markers_raises(self) -> None:
        with self.assertRaises(RuntimeError):
            update_diagram.render_updated_readme("# No markers here\n")

    def test_actual_readme_is_visible_and_in_sync(self) -> None:
        readme_text = update_diagram.README_PATH.read_text(encoding="utf-8")
        self.assertIn(update_diagram.START_MARKER, readme_text)
        self.assertIn(update_diagram.END_MARKER, readme_text)
        self.assertNotIn("<details>", readme_text)
        self.assertFalse(update_diagram.update_readme(check_only=True))
        self.assertEqual(update_diagram.main(["--check"]), 0)


if __name__ == "__main__":
    unittest.main()
