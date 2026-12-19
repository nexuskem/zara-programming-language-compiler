"""Generate an auto-updating SVG architecture diagram and keep README.md in sync."""

from __future__ import annotations

import argparse
import ast
from dataclasses import dataclass
from html import escape
from pathlib import Path
import re
from typing import Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
SAMPLES_DIR = ROOT_DIR / "samples"
README_PATH = ROOT_DIR / "README.md"
DIAGRAM_PATH = ROOT_DIR / "docs" / "architecture.svg"
REPO_SLUG = "nexuskem/zara-programming-language-compiler"


@dataclass(frozen=True)
class DiagramNode:
    """Single node in the generated architecture diagram."""

    node_id: str
    title: str
    subtitle: str
    kind: str  # "user", "module", "store"


@dataclass(frozen=True)
class DiagramEdge:
    """Directed edge between two diagram nodes."""

    source: str
    target: str
    label: str = ""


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
    """Convert a dotted module key into a safe node identifier."""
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
) -> dict[str, list[str]]:
    """Parse internal `src` imports and map each target module key to imported names."""
    self_key = _module_key(module_path, src_dir)
    package_parts = self_key.split(".")[:-1]
    tree = ast.parse(module_path.read_text(encoding="utf-8"), filename=str(module_path))
    imports: dict[str, list[str]] = {}

    def _record(target: Optional[str], symbol: Optional[str] = None) -> None:
        if not target:
            return
        bucket = imports.setdefault(target, [])
        if symbol and symbol not in bucket:
            bucket.append(symbol)

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                _record(_resolve_import_target(alias.name, valid_modules, self_key))
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                if node.module == "src":
                    for alias in node.names:
                        _record(_resolve_import_target(f"src.{alias.name}", valid_modules, self_key))
                else:
                    direct = _resolve_import_target(node.module, valid_modules, self_key)
                    if direct:
                        for alias in node.names:
                            _record(direct, alias.name)
                    else:
                        for alias in node.names:
                            _record(
                                _resolve_import_target(
                                    f"{node.module}.{alias.name}", valid_modules, self_key
                                )
                            )
            elif node.level >= 1:
                up = node.level - 1
                if up > len(package_parts):
                    continue
                base_parts = package_parts[: len(package_parts) - up]
                rel_prefix = ".".join(["src", *base_parts])
                if node.module:
                    direct = _resolve_import_target(
                        f"{rel_prefix}.{node.module}", valid_modules, self_key
                    )
                    if direct:
                        for alias in node.names:
                            _record(direct, alias.name)
                    else:
                        for alias in node.names:
                            _record(
                                _resolve_import_target(
                                    f"{rel_prefix}.{node.module}.{alias.name}",
                                    valid_modules,
                                    self_key,
                                )
                            )
                else:
                    for alias in node.names:
                        _record(
                            _resolve_import_target(
                                f"{rel_prefix}.{alias.name}", valid_modules, self_key
                            )
                        )

    return dict(sorted(imports.items()))


def _uses_samples(module_path: Path) -> bool:
    """Return True when a demo/runner module references sample .zara programs."""
    if "demo" not in module_path.stem:
        return False
    text = module_path.read_text(encoding="utf-8")
    return "samples/" in text or ".zara" in text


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


def _edge_label_for_import(src_key: str, target_key: str, symbols: list[str]) -> str:
    """Choose a concise, readable edge label for a module dependency."""
    if src_key == "main" and "run_demo" in symbols:
        return "calls run_demo"
    if target_key == "symbol_table":
        return "populates & queries"
    if target_key == "lexer":
        return "tokenizes source"
    if symbols:
        preview = ", ".join(symbols[:2])
        if len(symbols) > 2:
            preview += ", ..."
        return f"uses {preview}"
    return "imports"


def build_graph(
    root_dir: Path = ROOT_DIR,
    src_dir: Optional[Path] = None,
    samples_dir: Optional[Path] = None,
) -> tuple[list[DiagramNode], list[DiagramEdge]]:
    """Build the architecture nodes and directed edges from the codebase."""
    resolved_src = src_dir if src_dir is not None else root_dir / "src"
    resolved_samples = samples_dir if samples_dir is not None else root_dir / "samples"
    modules = _discover_modules(resolved_src)
    module_keys = {_module_key(path, resolved_src) for path in modules}
    commands = _extract_cli_commands(resolved_src / "main.py")

    nodes: list[DiagramNode] = [
        DiagramNode(node_id="user", title="Developer", subtitle="", kind="user")
    ]
    edges: list[DiagramEdge] = []

    for path in modules:
        key = _module_key(path, resolved_src)
        rel_path = path.relative_to(root_dir).as_posix()
        if key == "symbol_table":
            nodes.append(
                DiagramNode(
                    node_id=_node_id(key),
                    title="Scoped Symbol Table",
                    subtitle=f"[{rel_path}]",
                    kind="store",
                )
            )
        elif key == "main":
            nodes.append(
                DiagramNode(
                    node_id=_node_id(key),
                    title="CLI Entry",
                    subtitle=f"[{rel_path}]",
                    kind="module",
                )
            )
        else:
            custom_titles = {
                "sdt": "Syntax-Directed Translator",
                "tac": "TAC Generator",
                "tac_ir": "TAC IR Models",
                "tac_verifier": "TAC Verifier",
                "cfg": "Basic Blocks & CFG",
                "optimizer": "Code Optimizer",
            }
            pretty = custom_titles.get(
                key, key.replace(".", " / ").replace("_", " ").title()
            )
            nodes.append(
                DiagramNode(
                    node_id=_node_id(key),
                    title=pretty,
                    subtitle=f"[{rel_path}]",
                    kind="module",
                )
            )

    if "main" in module_keys:
        cli_label = f"runs {', '.join(commands)}" if commands else "runs cli"
        edges.append(DiagramEdge(source="user", target="mod_main", label=cli_label))

    sample_users: list[str] = []
    for path in modules:
        src_key = _module_key(path, resolved_src)
        src_nid = _node_id(src_key)
        for target_key, symbols in _extract_src_imports(
            path, module_keys, resolved_src
        ).items():
            edges.append(
                DiagramEdge(
                    source=src_nid,
                    target=_node_id(target_key),
                    label=_edge_label_for_import(src_key, target_key, symbols),
                )
            )
        if _uses_samples(path):
            sample_users.append(src_nid)

    if sample_users and resolved_samples.exists():
        nodes.append(
            DiagramNode(
                node_id="samples_zara",
                title="Sample Zara Source",
                subtitle="[samples/*.zara]",
                kind="module",
            )
        )
        for src_nid in sample_users:
            edges.append(
                DiagramEdge(source=src_nid, target="samples_zara", label="reads source")
            )

    return nodes, edges


def _assign_layers(
    nodes: list[DiagramNode],
    edges: list[DiagramEdge],
) -> dict[str, int]:
    """Compute topological longest-path layer indices for each node."""
    ranks: dict[str, int] = {node.node_id: 0 for node in nodes}
    for _ in range(len(nodes)):
        changed = False
        for edge in edges:
            candidate = ranks[edge.source] + 1
            if candidate > ranks[edge.target]:
                ranks[edge.target] = candidate
                changed = True
        if not changed:
            break
    return ranks


def _order_layers(
    nodes: list[DiagramNode],
    edges: list[DiagramEdge],
    ranks: dict[str, int],
) -> list[list[DiagramNode]]:
    """Group nodes by layer and sort each layer by parent barycenter."""
    by_rank: dict[int, list[DiagramNode]] = {}
    for node in nodes:
        by_rank.setdefault(ranks[node.node_id], []).append(node)

    parents_map: dict[str, list[str]] = {node.node_id: [] for node in nodes}
    for edge in edges:
        parents_map[edge.target].append(edge.source)

    ordered: list[list[DiagramNode]] = []
    x_index: dict[str, float] = {}
    for rank in sorted(by_rank):
        layer = by_rank[rank]
        layer.sort(
            key=lambda n: (
                (
                    sum(x_index[p] for p in parents_map[n.node_id] if p in x_index)
                    / max(1, sum(1 for p in parents_map[n.node_id] if p in x_index))
                )
                if any(p in x_index for p in parents_map[n.node_id])
                else 0.0,
                n.node_id,
            )
        )
        for idx, node in enumerate(layer):
            x_index[node.node_id] = float(idx)
        ordered.append(layer)
    return ordered


def _node_size(node: DiagramNode) -> tuple[float, float]:
    """Compute width and height for a node based on its kind and text."""
    if node.kind == "user":
        return 92.0, 92.0
    text_len = max(len(node.title), len(node.subtitle))
    width = max(188.0, text_len * 8.4 + 38.0)
    height = 72.0 if node.kind == "store" else 62.0
    return width, height


def _rounded_elbow_path(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    mid_y: float,
    radius: float = 10.0,
) -> str:
    """Create a smooth orthogonal SVG path from (x1, y1) to (x2, y2)."""
    if abs(x1 - x2) < 1.5:
        return f"M {x1:.1f} {y1:.1f} L {x2:.1f} {y2:.1f}"

    dx = x2 - x1
    r = min(radius, abs(dx) / 2.0, abs(mid_y - y1) / 2.0, abs(y2 - mid_y) / 2.0)
    sign = 1.0 if dx > 0 else -1.0
    return (
        f"M {x1:.1f} {y1:.1f} "
        f"L {x1:.1f} {mid_y - r:.1f} "
        f"Q {x1:.1f} {mid_y:.1f} {x1 + sign * r:.1f} {mid_y:.1f} "
        f"L {x2 - sign * r:.1f} {mid_y:.1f} "
        f"Q {x2:.1f} {mid_y:.1f} {x2:.1f} {mid_y + r:.1f} "
        f"L {x2:.1f} {y2:.1f}"
    )


def _render_node(node: DiagramNode, cx: float, cy: float, w: float, h: float) -> list[str]:
    """Render SVG markup for a single node centered at (cx, cy)."""
    left = cx - w / 2.0
    top = cy - h / 2.0
    parts: list[str] = []

    if node.kind == "user":
        r = w / 2.0
        parts.append(
            f'  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" '
            'fill="#e0e7ff" stroke="#6366f1" stroke-width="2.2"/>'
        )
        parts.append(
            f'  <text x="{cx:.1f}" y="{cy + 5:.1f}" text-anchor="middle" '
            'fill="#312e81" font-size="14" font-weight="600">'
            f"{escape(node.title)}</text>"
        )
        return parts

    if node.kind == "store":
        rx = w / 2.0
        ry = 10.0
        body_top = top + ry
        body_bottom = top + h - ry
        parts.append(
            f'  <path d="M {left:.1f} {body_top:.1f} '
            f'L {left:.1f} {body_bottom:.1f} '
            f'A {rx:.1f} {ry:.1f} 0 0 0 {left + w:.1f} {body_bottom:.1f} '
            f'L {left + w:.1f} {body_top:.1f} Z" '
            'fill="#fef3c7" stroke="#d97706" stroke-width="1.8"/>'
        )
        parts.append(
            f'  <ellipse cx="{cx:.1f}" cy="{body_top:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" '
            'fill="#fde68a" stroke="#d97706" stroke-width="1.8"/>'
        )
        parts.append(
            f'  <text x="{cx:.1f}" y="{cy + 1:.1f}" text-anchor="middle" '
            'fill="#78350f" font-size="13.5" font-weight="600">'
            f"{escape(node.title)}</text>"
        )
        parts.append(
            f'  <text x="{cx:.1f}" y="{cy + 18:.1f}" text-anchor="middle" '
            'fill="#92400e" font-size="11.5">'
            f"{escape(node.subtitle)}</text>"
        )
        return parts

    parts.append(
        f'  <rect x="{left:.1f}" y="{top:.1f}" width="{w:.1f}" height="{h:.1f}" rx="4" '
        'fill="#ccfbf1" stroke="#0f766e" stroke-width="1.8"/>'
    )
    parts.append(
        f'  <text x="{cx:.1f}" y="{cy - 4:.1f}" text-anchor="middle" '
        'fill="#134e4a" font-size="13.5" font-weight="600">'
        f"{escape(node.title)}</text>"
    )
    parts.append(
        f'  <text x="{cx:.1f}" y="{cy + 14:.1f}" text-anchor="middle" '
        'fill="#115e59" font-size="11.5">'
        f"{escape(node.subtitle)}</text>"
    )
    return parts


def build_svg_diagram(
    root_dir: Path = ROOT_DIR,
    src_dir: Optional[Path] = None,
    samples_dir: Optional[Path] = None,
    repo_slug: str = REPO_SLUG,
) -> str:
    """Render a dark-themed GitDiagram-style SVG flowchart of the compiler."""
    nodes, edges = build_graph(root_dir=root_dir, src_dir=src_dir, samples_dir=samples_dir)
    ranks = _assign_layers(nodes, edges)
    layers = _order_layers(nodes, edges, ranks)

    pad_x = 42.0
    pad_top = 34.0
    pad_bottom = 44.0
    gap_x = 36.0
    gap_y = 86.0

    sizes = {node.node_id: _node_size(node) for node in nodes}
    layer_widths = [
        sum(sizes[n.node_id][0] for n in layer) + gap_x * max(0, len(layer) - 1)
        for layer in layers
    ]
    canvas_w = max(720.0, max(layer_widths, default=0.0) + pad_x * 2.0)

    positions: dict[str, tuple[float, float]] = {}
    y_cursor = pad_top
    for layer in layers:
        layer_h = max(sizes[n.node_id][1] for n in layer)
        total_w = sum(sizes[n.node_id][0] for n in layer) + gap_x * max(0, len(layer) - 1)
        x_cursor = (canvas_w - total_w) / 2.0
        cy = y_cursor + layer_h / 2.0
        for node in layer:
            w, _ = sizes[node.node_id]
            positions[node.node_id] = (x_cursor + w / 2.0, cy)
            x_cursor += w + gap_x
        y_cursor += layer_h + gap_y

    canvas_h = y_cursor - gap_y + pad_bottom

    outgoing_by_src: dict[str, list[DiagramEdge]] = {}
    incoming_by_dst: dict[str, list[DiagramEdge]] = {}
    for edge in edges:
        outgoing_by_src.setdefault(edge.source, []).append(edge)
        incoming_by_dst.setdefault(edge.target, []).append(edge)

    for src_edges in outgoing_by_src.values():
        src_edges.sort(key=lambda e: positions[e.target][0])
    for dst_edges in incoming_by_dst.values():
        dst_edges.sort(key=lambda e: positions[e.source][0])

    svg_lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {canvas_w:.0f} {canvas_h:.0f}" '
        f'width="{canvas_w:.0f}" height="{canvas_h:.0f}" role="img" '
        f'aria-label="Architecture diagram of {escape(repo_slug)}">',
        "  <defs>",
        '    <marker id="arrow" viewBox="0 0 10 10" refX="8.5" refY="5" '
        'markerWidth="7" markerHeight="7" orient="auto-start-reverse">',
        '      <path d="M 1 1.5 L 8.5 5 L 1 8.5 z" fill="#e5a95d"/>',
        "    </marker>",
        "  </defs>",
        f'  <rect width="{canvas_w:.0f}" height="{canvas_h:.0f}" rx="8" fill="#16161d"/>',
        '  <g font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, \'Segoe UI\', Roboto, sans-serif">',
    ]

    for idx, edge in enumerate(edges):
        sx, sy = positions[edge.source]
        sw, sh = sizes[edge.source]
        tx, ty = positions[edge.target]
        tw, th = sizes[edge.target]

        src_list = outgoing_by_src[edge.source]
        dst_list = incoming_by_dst[edge.target]
        s_i = src_list.index(edge)
        d_i = dst_list.index(edge)

        s_spread = min(sw * 0.55, 24.0 * max(0, len(src_list) - 1))
        d_spread = min(tw * 0.55, 24.0 * max(0, len(dst_list) - 1))
        x1 = sx - s_spread / 2.0 + (s_spread * s_i / max(1, len(src_list) - 1)) if len(src_list) > 1 else sx
        x2 = tx - d_spread / 2.0 + (d_spread * d_i / max(1, len(dst_list) - 1)) if len(dst_list) > 1 else tx
        y1 = sy + sh / 2.0
        y2 = ty - th / 2.0 - 2.0

        # Offset elbow height only when edges cross or share a target to keep symmetric fans level
        if len(src_list) > 2:
            mid_offset = (s_i - (len(src_list) - 1) / 2.0) * 7.0
        elif len(dst_list) > 1:
            mid_offset = (d_i - (len(dst_list) - 1) / 2.0) * 8.0
        else:
            mid_offset = 0.0
        mid_y = (y1 + y2) / 2.0 + mid_offset
        path_d = _rounded_elbow_path(x1, y1, x2, y2, mid_y)
        svg_lines.append(
            f'  <path d="{path_d}" fill="none" stroke="#e5a95d" '
            'stroke-width="1.6" marker-end="url(#arrow)"/>'
        )

        if edge.label:
            if len(dst_list) > 1:
                label_x = (x1 + x2) / 2.0
                label_y = mid_y
            elif abs(x1 - x2) >= 1.5:
                label_x = x2
                label_y = (mid_y + y2) / 2.0 - 2.0
            else:
                label_x = x1
                label_y = (y1 + y2) / 2.0
            pill_w = max(58.0, len(edge.label) * 6.8 + 16.0)
            pill_h = 22.0
            svg_lines.append(
                f'  <rect x="{label_x - pill_w / 2.0:.1f}" y="{label_y - pill_h / 2.0:.1f}" '
                f'width="{pill_w:.1f}" height="{pill_h:.1f}" rx="4" fill="#22222c"/>'
            )
            svg_lines.append(
                f'  <text x="{label_x:.1f}" y="{label_y + 4:.1f}" text-anchor="middle" '
                'fill="#e4e4e7" font-size="11.5" font-weight="500">'
                f"{escape(edge.label)}</text>"
            )
            _ = idx

    for node in nodes:
        cx, cy = positions[node.node_id]
        w, h = sizes[node.node_id]
        svg_lines.extend(_render_node(node, cx, cy, w, h))

    svg_lines.append(
        f'  <text x="{canvas_w / 2.0:.1f}" y="{canvas_h - 14.0:.1f}" text-anchor="middle" '
        'fill="#9ca3af" font-size="11.5">'
        f"gitdiagram.com/{escape(repo_slug)}</text>"
    )
    svg_lines.extend(["  </g>", "</svg>", ""])
    return "\n".join(svg_lines)


def update_diagram_file(
    diagram_path: Path = DIAGRAM_PATH,
    root_dir: Path = ROOT_DIR,
    check_only: bool = False,
) -> bool:
    """Write docs/architecture.svg (or check if it is up to date)."""
    rendered = build_svg_diagram(root_dir=root_dir)
    current = diagram_path.read_text(encoding="utf-8") if diagram_path.exists() else ""
    if rendered == current:
        return False
    if not check_only:
        diagram_path.parent.mkdir(parents=True, exist_ok=True)
        diagram_path.write_text(rendered, encoding="utf-8")
    return True


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Generate or verify the architecture SVG diagram.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check whether docs/architecture.svg is up to date without modifying it.",
    )
    args = parser.parse_args(argv)

    needs_update = update_diagram_file(check_only=args.check)
    if args.check:
        if needs_update:
            print("docs/architecture.svg is out of date. Run: python3 scripts/update_diagram.py")
            return 1
        print("docs/architecture.svg is up to date.")
        return 0

    print(
        "docs/architecture.svg updated."
        if needs_update
        else "docs/architecture.svg is already up to date."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
