"""Tiny AST used by the Zara parser."""
from __future__ import annotations
from typing import List, Optional


class Node:
    def __init__(self, kind: str, children: Optional[List["Node"]] = None, value=None):
        self.kind = kind
        self.children = children or []
        self.value = value

    def pretty(self, indent: int = 0) -> str:
        pad = "  " * indent
        label = self.kind if self.value is None else f"{self.kind}({self.value})"
        lines = [pad + label]
        for c in self.children:
            lines.append(c.pretty(indent + 1))
        return "\n".join(lines)

    def sexpr(self) -> str:
        """Compact form, handy for tests: (BinOp(+) (Num(1)) (Num(2)))"""
        label = self.kind if self.value is None else f"{self.kind}({self.value})"
        if not self.children:
            return label
        return "(" + label + " " + " ".join(c.sexpr() for c in self.children) + ")"

    def __repr__(self) -> str:
        return self.sexpr()
