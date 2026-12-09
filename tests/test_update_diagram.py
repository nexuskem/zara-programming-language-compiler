"""Tests for the SVG architecture diagram generator."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from scripts import update_diagram


class TestDiagramGenerator(unittest.TestCase):
    def test_repo_graph_and_svg_structure(self) -> None:
        svg = update_diagram.build_svg_diagram()
        root = ET.fromstring(svg)
        self.assertTrue(root.tag.endswith("svg"))

        for expected in (
            "Developer",
            "CLI Entry",
            "[src/main.py]",
            "Week01 Demo",
            "Week02 Demo",
            "Scoped Symbol Table",
            "[src/symbol_table.py]",
            "Lexer",
            "[src/lexer.py]",
            "Sample Zara Source",
            "runs week1, week2",
            "calls run_demo",
            "populates &amp; queries",
            "tokenizes source",
            "gitdiagram.com/nexuskem/zara-programming-language-compiler",
        ):
            self.assertIn(expected, svg)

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

            nodes, edges = update_diagram.build_graph(root_dir=root, src_dir=src)
            node_ids = {n.node_id for n in nodes}
            edge_pairs = {(e.source, e.target) for e in edges}

            self.assertIn("mod_parser_rd_parser", node_ids)
            self.assertIn("mod_parser_ast_nodes", node_ids)
            self.assertIn(("user", "mod_main"), edge_pairs)
            self.assertIn(("mod_main", "mod_parser_rd_parser"), edge_pairs)
            self.assertIn(("mod_parser_rd_parser", "mod_parser_ast_nodes"), edge_pairs)
            self.assertIn(("mod_parser_rd_parser", "mod_lexer"), edge_pairs)

            svg = update_diagram.build_svg_diagram(root_dir=root, src_dir=src)
            ET.fromstring(svg)
            self.assertIn("[src/parser/rd_parser.py]", svg)

    def test_update_diagram_file_and_check_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            diagram_file = Path(tmp) / "docs" / "architecture.svg"
            self.assertTrue(
                update_diagram.update_diagram_file(diagram_path=diagram_file, check_only=True)
            )
            self.assertFalse(diagram_file.exists())

            self.assertTrue(
                update_diagram.update_diagram_file(diagram_path=diagram_file, check_only=False)
            )
            self.assertTrue(diagram_file.exists())
            self.assertFalse(
                update_diagram.update_diagram_file(diagram_path=diagram_file, check_only=True)
            )

    def test_actual_readme_and_diagram_in_sync(self) -> None:
        readme_text = update_diagram.README_PATH.read_text(encoding="utf-8")
        self.assertIn("./docs/architecture.svg", readme_text)
        self.assertTrue(readme_text.rstrip().endswith(
            "https://gitdiagram.com/nexuskem/zara-programming-language-compiler)."
        ))
        self.assertFalse(update_diagram.update_diagram_file(check_only=True))
        self.assertEqual(update_diagram.main(["--check"]), 0)


if __name__ == "__main__":
    unittest.main()
