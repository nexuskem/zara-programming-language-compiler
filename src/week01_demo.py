"""Week 1 declaration scanner and symbol table demo."""

from __future__ import annotations

import argparse
from pathlib import Path
import re
from typing import Any, Optional

from src.symbol_table import DataType, SymbolKind, SymbolTable

_SUBPROGRAM_RE = re.compile(
    r"^(function|method)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(([^)]*)\)\s*:\s*([A-Za-z_][A-Za-z0-9_]*(?:\s*<\s*[A-Za-z_][A-Za-z0-9_]*\s*>)?)\s*\{$"
)
_ARRAY_SIZED_RE = re.compile(
    r"^Array\s*<\s*([A-Za-z_][A-Za-z0-9_]*)\s*>\s+([A-Za-z_][A-Za-z0-9_]*)\s*\[\s*(\d+)\s*\]\s*;$"
)
_ARRAY_INIT_RE = re.compile(
    r"^Array\s*<\s*([A-Za-z_][A-Za-z0-9_]*)\s*>\s+([A-Za-z_][A-Za-z0-9_]*)\s*(?:=\s*(.+?))?\s*;$"
)
_STACK_DECL_RE = re.compile(
    r"^Stack\s*<\s*([A-Za-z_][A-Za-z0-9_]*)\s*>\s+([A-Za-z_][A-Za-z0-9_]*)\s*;$"
)
_SCALAR_DECL_RE = re.compile(
    r"^(Integer|Float|String)\s+([A-Za-z_][A-Za-z0-9_]*)\s*(?:=\s*(.+?))?\s*;$"
)
_ASSIGN_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+?)\s*;$")
_INT_RE = re.compile(r"^-?\d+$")
_FLOAT_RE = re.compile(r"^-?\d+\.\d+$")


def _strip_comments_preserve_lines(source: str) -> str:
    """Strip // and /* */ comments outside strings without shifting line numbers."""
    result: list[str] = []
    i = 0
    n = len(source)
    in_string = False

    while i < n:
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""

        if in_string:
            result.append(ch)
            if ch == "\\" and i + 1 < n:
                result.append(nxt)
                i += 2
                continue
            if ch == '"':
                in_string = False
            i += 1
            continue

        if ch == '"':
            in_string = True
            result.append(ch)
            i += 1
        elif ch == "/" and nxt == "/":
            i += 2
            while i < n and source[i] != "\n":
                i += 1
        elif ch == "/" and nxt == "*":
            i += 2
            while i < n:
                if source[i] == "*" and (i + 1 < n and source[i + 1] == "/"):
                    i += 2
                    break
                if source[i] == "\n":
                    result.append("\n")
                i += 1
        else:
            result.append(ch)
            i += 1

    return "".join(result)


def _split_top_level_commas(text: str) -> list[str]:
    """Split on commas outside quotes, brackets, and parentheses."""
    parts: list[str] = []
    current: list[str] = []
    in_string = False
    depth = 0
    i = 0

    while i < len(text):
        ch = text[i]
        if in_string:
            current.append(ch)
            if ch == "\\" and i + 1 < len(text):
                current.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_string = False
        else:
            if ch == '"':
                in_string = True
                current.append(ch)
            elif ch in "(<[":
                depth += 1
                current.append(ch)
            elif ch in ")>]":
                depth = max(0, depth - 1)
                current.append(ch)
            elif ch == "," and depth == 0:
                parts.append("".join(current).strip())
                current = []
                i += 1
                continue
            else:
                current.append(ch)
        i += 1

    tail = "".join(current).strip()
    if tail:
        parts.append(tail)
    return parts


def _parse_value(expr: str) -> Any:
    """Convert literal Zara expressions to Python values; leave other expressions as text."""
    text = expr.strip()
    if text.startswith('"') and text.endswith('"') and len(text) >= 2:
        return text[1:-1]
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        if not inner:
            return []
        return [_parse_value(item) for item in _split_top_level_commas(inner)]
    if _INT_RE.match(text):
        return int(text)
    if _FLOAT_RE.match(text):
        return float(text)
    return text


def _parse_parameters(param_str: str) -> list[tuple[str, str]]:
    """Parse parameter declarations like 'Integer x, Array<Float> vals'."""
    stripped = param_str.strip()
    if not stripped:
        return []

    params: list[tuple[str, str]] = []
    for item in _split_top_level_commas(stripped):
        tokens = item.rsplit(maxsplit=1)
        if len(tokens) != 2:
            raise ValueError(f"Malformed parameter declaration: '{item}'.")
        p_type, p_name = tokens[0].strip(), tokens[1].strip()
        params.append((p_name, p_type))
    return params


def populate_symbol_table_from_source(source: str) -> SymbolTable:
    """Scan Zara variable declarations and subprograms into a SymbolTable.

    Temporary Week 1 loader used before the Week 2 lexer and Week 3 parser are built.
    """
    table = SymbolTable()
    cleaned = _strip_comments_preserve_lines(source)
    opened_scopes: list[bool] = []

    for line_no, raw_line in enumerate(cleaned.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue

        # Close block scope before checking if the same line opens a new one (e.g. "} else {").
        if line.startswith("}"):
            if opened_scopes and opened_scopes.pop():
                table.exit_scope()
            line = line[1:].strip()
            if not line:
                continue

        sub_match = _SUBPROGRAM_RE.match(line)
        if sub_match:
            kw, name, param_str, ret_type = sub_match.groups()
            kind = SymbolKind.FUNCTION if kw == "function" else SymbolKind.METHOD
            params = _parse_parameters(param_str)
            table.add(
                name,
                ret_type,
                kind=kind,
                parameters=params,
                return_type=ret_type,
                initialized=True,
                line=line_no,
            )
            table.enter_scope(name)
            opened_scopes.append(True)
            for p_name, p_type in params:
                table.add(p_name, p_type, kind=SymbolKind.PARAMETER, initialized=True, line=line_no)
            continue

        if line.endswith("{"):
            table.enter_scope(f"{table.current_scope}#block@{line_no}")
            opened_scopes.append(True)
            continue

        if line.endswith("}"):
            if opened_scopes and opened_scopes.pop():
                table.exit_scope()
            continue

        arr_sized = _ARRAY_SIZED_RE.match(line)
        if arr_sized:
            elem_type, name, size_str = arr_sized.groups()
            table.add(
                name,
                DataType.ARRAY,
                element_type=elem_type,
                size=int(size_str),
                initialized=False,
                line=line_no,
            )
            continue

        arr_init = _ARRAY_INIT_RE.match(line)
        if arr_init:
            elem_type, name, expr = arr_init.groups()
            val = _parse_value(expr) if expr is not None else None
            arr_size = len(val) if isinstance(val, list) else None
            table.add(
                name,
                DataType.ARRAY,
                element_type=elem_type,
                size=arr_size,
                value=val,
                initialized=val is not None,
                line=line_no,
            )
            continue

        stack_match = _STACK_DECL_RE.match(line)
        if stack_match:
            elem_type, name = stack_match.groups()
            table.add(
                name,
                DataType.STACK,
                element_type=elem_type,
                initialized=True,
                value=[],
                line=line_no,
            )
            continue

        scalar_match = _SCALAR_DECL_RE.match(line)
        if scalar_match:
            dtype, name, expr = scalar_match.groups()
            val = _parse_value(expr) if expr is not None else None
            table.add(
                name,
                dtype,
                value=val,
                initialized=val is not None,
                line=line_no,
            )
            continue

        assign_match = _ASSIGN_RE.match(line)
        if assign_match:
            name, expr = assign_match.groups()
            if table.search(name):
                table.update(name, value=_parse_value(expr), initialized=True)
            continue

    return table


def run_demo(source_path: Path) -> SymbolTable:
    """Load a Zara file, print its symbol table, and run basic lookup checks."""
    source_text = source_path.read_text(encoding="utf-8")
    table = populate_symbol_table_from_source(source_text)

    print(f"Week 1 Symbol Table ({source_path})\n")
    print(table.format_table(include_closed_scopes=True))

    print("\nChecks:")
    all_entries = table.all_symbols(include_closed_scopes=True)
    print(f"Total symbols: {len(all_entries)}")

    if table.search("totalStudents"):
        print(f"search('totalStudents') in global: {table.search('totalStudents')}")
    if table.search("scaled", scope="computeScaledScore"):
        print(
            "search('scaled') in 'computeScaledScore': "
            f"{table.search('scaled', scope='computeScaledScore')}"
        )
        print(f"search('scaled') in global scope: {table.search('scaled')}")

    if table.search("scores"):
        arr_entry = table.retrieve("scores")
        print(f"retrieve('scores'): kind={arr_entry.kind.value}, type={arr_entry.type_display}")
    if table.search("computeScaledScore"):
        fn_entry = table.retrieve("computeScaledScore")
        print(f"retrieve('computeScaledScore'): kind={fn_entry.kind.value}, signature={fn_entry.type_display}")

    if table.search("maxCapacity"):
        before = table.retrieve("maxCapacity").value
        updated = table.update("maxCapacity", value=60)
        print(f"update('maxCapacity', value=60): {before!r} -> {updated.value!r}")

    return table


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run Week 1 Zara symbol table demo.")
    parser.add_argument(
        "source",
        nargs="?",
        default="samples/valid/week01_symbols.zara",
        help="Path to the Zara source file.",
    )
    args = parser.parse_args(argv)
    run_demo(Path(args.source))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
