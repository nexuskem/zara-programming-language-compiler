"""Keep the GitDiagram image URL cache-buster in README.md up to date."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import re
from typing import Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
README_PATH = ROOT_DIR / "README.md"
REPO_SLUG = "nexuskem/zara-programming-language-compiler"

GITDIAGRAM_IMG_RE = re.compile(
    rf"(https://gitdiagram\.com/{re.escape(REPO_SLUG)}/diagram\.png)(?:\?v=[A-Za-z0-9]+)?"
)


def compute_repo_fingerprint(root_dir: Path = ROOT_DIR) -> str:
    """Return an 8-char hash of tracked compiler source and sample files."""
    digest = hashlib.sha256()
    for folder_name in ("src", "samples"):
        folder = root_dir / folder_name
        if not folder.exists():
            continue
        for path in sorted(folder.rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts or path.suffix == ".pyc":
                continue
            rel = path.relative_to(root_dir).as_posix()
            digest.update(rel.encode("utf-8"))
            digest.update(b"\0")
            digest.update(path.read_bytes())
            digest.update(b"\0")
    return digest.hexdigest()[:8]


def render_updated_readme(readme_text: str, version: str) -> str:
    """Update the GitDiagram image query parameter in README.md."""
    if not GITDIAGRAM_IMG_RE.search(readme_text):
        raise RuntimeError(
            f"Missing GitDiagram image URL for {REPO_SLUG} in README."
        )
    return GITDIAGRAM_IMG_RE.sub(rf"\1?v={version}", readme_text)


def update_readme(
    readme_path: Path = README_PATH,
    root_dir: Path = ROOT_DIR,
    check_only: bool = False,
) -> bool:
    """Update README.md in place (or check only). Returns True if changes are needed."""
    original = readme_path.read_text(encoding="utf-8")
    version = compute_repo_fingerprint(root_dir=root_dir)
    updated = render_updated_readme(original, version)

    if updated == original:
        return False
    if not check_only:
        readme_path.write_text(updated, encoding="utf-8")
    return True


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Refresh or verify the GitDiagram cache-buster version in README.md."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check whether README.md matches the current source fingerprint.",
    )
    args = parser.parse_args(argv)

    needs_update = update_readme(check_only=args.check)
    if args.check:
        if needs_update:
            print("README.md GitDiagram URL is out of date. Run: python3 scripts/update_diagram.py")
            return 1
        print("README.md GitDiagram URL is up to date.")
        return 0

    print(
        "README.md GitDiagram URL updated."
        if needs_update
        else "README.md GitDiagram URL is already up to date."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
