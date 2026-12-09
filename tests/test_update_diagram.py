"""Tests for the GitDiagram README updater."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from scripts import update_diagram


class TestGitDiagramUpdater(unittest.TestCase):
    def test_fingerprint_changes_when_source_changes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "src"
            samples = root / "samples"
            src.mkdir()
            samples.mkdir()
            (src / "lexer.py").write_text("x = 1\n", encoding="utf-8")
            (samples / "demo.zara").write_text("Integer a = 1;\n", encoding="utf-8")

            first = update_diagram.compute_repo_fingerprint(root_dir=root)
            (src / "lexer.py").write_text("x = 2\n", encoding="utf-8")
            second = update_diagram.compute_repo_fingerprint(root_dir=root)

            self.assertEqual(len(first), 8)
            self.assertNotEqual(first, second)

    def test_update_readme_and_check_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            (root / "src" / "main.py").write_text("print('hi')\n", encoding="utf-8")
            readme = root / "README.md"
            readme.write_text(
                "[![Diagram](https://gitdiagram.com/nexuskem/zara-programming-language-compiler/diagram.png?v=old12345)]"
                "(https://gitdiagram.com/nexuskem/zara-programming-language-compiler?utm_source=readme&utm_medium=picture)\n",
                encoding="utf-8",
            )

            self.assertTrue(update_diagram.update_readme(readme_path=readme, root_dir=root, check_only=True))
            self.assertTrue(update_diagram.update_readme(readme_path=readme, root_dir=root, check_only=False))
            self.assertFalse(update_diagram.update_readme(readme_path=readme, root_dir=root, check_only=True))
            self.assertNotIn("?v=old12345", readme.read_text(encoding="utf-8"))

    def test_missing_gitdiagram_url_raises(self) -> None:
        with self.assertRaises(RuntimeError):
            update_diagram.render_updated_readme("# No GitDiagram URL\n", "abc12345")

    def test_actual_readme_has_gitdiagram_at_bottom_and_is_in_sync(self) -> None:
        readme_text = update_diagram.README_PATH.read_text(encoding="utf-8")
        self.assertIn(
            "https://gitdiagram.com/nexuskem/zara-programming-language-compiler/diagram.png?v=",
            readme_text,
        )
        self.assertIn(
            "https://gitdiagram.com/nexuskem/zara-programming-language-compiler?utm_source=readme&utm_medium=picture",
            readme_text,
        )
        self.assertGreater(readme_text.index("## Architecture"), readme_text.index("## Project Layout"))
        self.assertFalse(update_diagram.update_readme(check_only=True))
        self.assertEqual(update_diagram.main(["--check"]), 0)


if __name__ == "__main__":
    unittest.main()
