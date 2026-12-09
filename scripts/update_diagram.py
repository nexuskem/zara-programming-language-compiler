"""Generate the repository Mermaid architecture diagram in README.md."""

from __future__ import annotations

import argparse
import ast
import hashlib
from pathlib import Path
import re
from typing import Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
README_PATH = ROOT_DIR / "README.md"
REPO_SLUG = "nexuskem/zara-programming-language-compiler"

START_MARKER = "<!-- ARCHITECTURE_DIAGRAM:START -->"
END_MARKER = "<!-- ARCHITECTURE_DIAGRAM:END -->"
GITDIAGRAM_IMG_RE = re.compile(
    rf"(https://gitdiagram\.com/{re.escape(REPO_SLUG)}/diagram\.png)(?:\?v=[A-Za-z0-9]+)?"
)


def _discover_modules(src_dir: Path = SRC_DIR) -> list[Path]:
    """Return sorted Python module paths under src/, excluding __init__.py and caches."""
    if not src_dir.exists():
        return []
    modules: list[Path] = []
    for path in src_dir.rglob("*.py"):
        if path.name == "__init__.py" or "__pycache__" in path.parts:
            continue
        if any(part.startswith(".") for part in path.relative_to(src_dir).parts):
            continue
        modules.append(path)
    return sorted(modules)


def _module_key(module_path: Path, src_dir: Path = SRC_DIR) -> str:
    """Return dotted module key relative to src/ (e.g., 'lexer' or 'parser.ast')."""
    rel = module_path.relative_to(src_dir).with_suffix("")
    return ".".join(rel.parts)


def _node_id(module_key: str) -> str:
    """Convert a dotted module key into a safe Mermaid node identifier."""
    return f"mod_{re.sub(r'[^A-Za-z0-9_]', '_', module_key)}"


def _resolve_import_target(
    imported: str,
    valid_modules: set[str],
    self_key: str,
) -> Optional[str]:
    """Match an absolute `src.<...>` import path to a known module key."""
    if not imported.startswith("src."):
        return None
    candidate = imported[4:]
    # Strip trailing symbol name when `from src.mod import Symbol` or `src.pkg.mod.Symbol`
    while candidate:
        if candidate in valid_modules and candidate != self_key:
            return candidate
        if "." not in candidate:
            break
        candidate = candidate.rsplit(".", 1)[0]
    return None


def _extract_src_imports(
    module_path: Path,
    valid_modules: set[str],
    src_dir: Path = SRC_DIR,
) -> list[str]:
    """Parse internal `src` absolute and relative imports from a module using AST."""
    self_key = _module_key(module_path, src_dir)
    package_parts = self_key.split(".")[:-1]
    tree = ast.parse(module_path.read_text(encoding="utf-8"), filename=str(module_path))
    imports: set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                target = _resolve_import_target(alias.name, valid_modules, self_key)
                if target:
                    imports.add(target)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                if node.module == "src":
                    for alias in node.names:
                        target = _resolve_import_target(f"src.{alias.name}", valid_modules, self_key)
                        if target:
                            imports.add(target)
                else:
                    target = _resolve_import_target(node.module, valid_modules, self_key)
                    if target:
                        imports.add(target)
                    for alias in node.names:
                        sub_target = _resolve_import_target(
                            f"{node.module}.{alias.name}", valid_modules, self_key
                        )
                        if sub_target:
                            imports.add(sub_target)
            elif node.level >= 1:
                up = node.level - 1
                if up > len(package_parts):
                    continue
                base_parts = package_parts[: len(package_parts) - up]
                rel_prefix = ".".join(["src", *base_parts])
                if node.module:
                    target = _resolve_import_target(
                        f"{rel_prefix}.{node.module}", valid_modules, self_key
                    )
                    if target:
                        imports.add(target)
                    for alias in node.names:
                        sub_target = _resolve_import_target(
                            f"{rel_prefix}.{node.module}.{alias.name}", valid_modules, self_key
                        )
                        if sub_target:
                            imports.add(sub_target)
                else:
                    for alias in node.names:
                        target = _resolve_import_target(
                            f"{rel_prefix}.{alias.name}", valid_modules, self_key
                        )
                        if target:
                            imports.add(target)

    return sorted(imports)


def _extract_cli_commands(main_path: Path) -> list[str]:
    """Read subparser command names from src/main.py (e.g., week1, week2)."""
    if not main_path.exists():
        return []
    tree = ast.parse(main_path.read_text(encoding="utf-8"), filename=str(main_path))
    commands: list[str] = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "add_parser"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            commands.append(node.args[0].value)
    return commands


def build_mermaid_diagram(
    root_dir: Path = ROOT_DIR,
    src_dir: Optional[Path] = None,
    repo_slug: str = REPO_SLUG,
) -> str:
    """Build a Mermaid flowchart representing the current src/ module graph."""
    resolved_src = src_dir if src_dir is not None else root_dir / "src"
    modules = _discover_modules(resolved_src)
    module_keys = {_module_key(path, resolved_src) for path in modules}
    commands = _extract_cli_commands(resolved_src / "main.py")

    lines = ["```mermaid", "flowchart TD"]
    cli_label = ", ".join(commands) if commands else "cli"
    lines.append('    user(("Developer / CLI"))')

    for path in modules:
        key = _module_key(path, resolved_src)
        nid = _node_id(key)
        rel_path = path.relative_to(root_dir).as_posix()
        if key == "symbol_table":
            lines.append(f'    {nid}[("Symbol Table<br/>[{rel_path}]")]')
        elif key == "main":
            lines.append(f'    {nid}["CLI Entry<br/>[{rel_path}]"]')
        else:
            pretty = key.replace(".", " / ").replace("_", " ").title()
            lines.append(f'    {nid}["{pretty}<br/>[{rel_path}]"]')

    if "main" in module_keys:
        lines.append(f'    user -->|"{cli_label}"| mod_main')

    for path in modules:
        src_key = _module_key(path, resolved_src)
        src_nid = _node_id(src_key)
        for target_key in _extract_src_imports(path, module_keys, resolved_src):
            lines.append(f"    {src_nid} --> {_node_id(target_key)}")

    for path in modules:
        key = _module_key(path, resolved_src)
        rel_path = path.relative_to(root_dir).as_posix()
        lines.append(
            f'    click {_node_id(key)} "https://github.com/{repo_slug}/blob/main/{rel_path}"'
        )

    lines.extend(
        [
            "    classDef toneIndigo fill:#e0e7ff,stroke:#4f46e5,stroke-width:1.5px,color:#312e81",
            "    classDef toneAmber fill:#fef3c7,stroke:#d97706,stroke-width:1.5px,color:#78350f",
            "    classDef toneTeal fill:#ccfbf1,stroke:#0f766e,stroke-width:1.5px,color:#134e4a",
            "    class user toneIndigo",
        ]
    )

    teal_nodes = [_node_id(_module_key(p, resolved_src)) for p in modules if _module_key(p, resolved_src) != "symbol_table"]
    if teal_nodes:
        lines.append(f"    class {','.join(teal_nodes)} toneTeal")
    if "symbol_table" in module_keys:
        lines.append("    class mod_symbol_table toneAmber")

    lines.append("```")
    return "\n".join(lines)


def _source_fingerprint(diagram_block: str) -> str:
    """Short hash of the generated diagram for cache-busting hosted image URLs."""
    return hashlib.sha256(diagram_block.encode("utf-8")).hexdigest()[:8]


def render_updated_readme(
    readme_text: str,
    diagram_block: Optional[str] = None,
) -> str:
    """Return updated README text with the latest architecture diagram block."""
    if START_MARKER not in readme_text or END_MARKER not in readme_text:
        raise RuntimeError(f"Missing {START_MARKER} / {END_MARKER} markers in README.")

    block = diagram_block if diagram_block is not None else build_mermaid_diagram()
    replacement = f"{START_MARKER}\n{block}\n{END_MARKER}"
    updated = re.sub(
        rf"{re.escape(START_MARKER)}.*?{re.escape(END_MARKER)}",
        lambda _: replacement,
        readme_text,
        count=1,
        flags=re.DOTALL,
    )

    fingerprint = _source_fingerprint(block)
    return GITDIAGRAM_IMG_RE.sub(rf"\1?v={fingerprint}", updated)


def update_readme(
    readme_path: Path = README_PATH,
    check_only: bool = False,
) -> bool:
    """Update README.md in place (or check only). Returns True if changes are needed/applied."""
    original = readme_path.read_text(encoding="utf-8")
    updated = render_updated_readme(original)

    if updated == original:
        return False
    if not check_only:
        readme_path.write_text(updated, encoding="utf-8")
    return True


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Update or verify the README architecture diagram.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check whether README.md is up to date without modifying it.",
    )
    args = parser.parse_args(argv)

    needs_update = update_readme(check_only=args.check)
    if args.check:
        if needs_update:
            print("README.md architecture diagram is out of date. Run: python3 scripts/update_diagram.py")
            return 1
        print("README.md architecture diagram is up to date.")
        return 0

    print("README.md architecture diagram updated." if needs_update else "README.md is already up to date.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
