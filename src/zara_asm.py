"""Target assembly data structures and formatters for ZaraASM (Week 10)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

WORD_SIZE = 8


class CodeGenError(Exception):
    """Raised when lowering TAC into ZaraASM fails."""


@dataclass(frozen=True)
class AsmInstruction:
    """Single ZaraASM instruction, label, directive, or comment line."""

    opcode: str
    operands: tuple[str, ...] = ()
    comment: str = ""
    is_label: bool = False
    is_directive: bool = False

    def format(self) -> str:
        """Render this line in readable ZaraASM syntax."""
        if self.opcode == ";":
            return f"; {self.comment}" if self.comment else ";"
        if self.is_label:
            line = f"{self.opcode}:"
            return f"{line:<32} ; {self.comment}" if self.comment else line
        if self.is_directive:
            body = f"{self.opcode} {', '.join(self.operands)}" if self.operands else self.opcode
            return f"{body:<32} ; {self.comment}" if self.comment else body
        body = f"{self.opcode} {', '.join(self.operands)}" if self.operands else self.opcode
        if self.comment:
            return f"    {body:<28} ; {self.comment}"
        return f"    {body}"


@dataclass(frozen=True)
class ClassLayout:
    """Resolved memory layout and method dispatch table for a Zara class."""

    name: str
    superclass: Optional[str]
    own_fields: tuple[tuple[str, str], ...]
    field_offsets: dict[str, int]
    field_types: dict[str, str]
    methods: dict[str, str]  # method_name -> target label (e.g. method_Dog_speak)
    size: int  # total object field storage size in bytes (excluding class header)


@dataclass(frozen=True)
class FrameLayout:
    """Stack frame layout for a single function or method."""

    name: str
    kind: str  # "function" or "method"
    class_name: Optional[str]
    params: tuple[str, ...]
    param_offsets: dict[str, int]  # positive byte offsets from FP ([FP + offset])
    local_offsets: dict[str, int]  # positive magnitudes for [FP - offset]
    local_size: int  # bytes reserved below FP


@dataclass(frozen=True)
class AsmProgram:
    """Complete lowered ZaraASM program with metadata and layouts."""

    instructions: tuple[AsmInstruction, ...]
    globals_map: dict[str, str]  # global_name -> global_type
    string_pool: dict[str, str]  # label -> unquoted string literal value
    class_layouts: dict[str, ClassLayout]
    frame_layouts: dict[str, FrameLayout]
    register_count: int
    source_tac_count: int

    def format_asm(self) -> str:
        """Render the full ZaraASM listing."""
        return format_asm(self.instructions)

    def format_layouts(self) -> str:
        """Render class field/vtable layouts and subprogram stack frames."""
        lines: list[str] = []
        if self.class_layouts:
            lines.append("Class Layouts & Dispatch Tables:")
            for cls in self.class_layouts.values():
                header = f"  {cls.name}" + (f" extends {cls.superclass}" if cls.superclass else "")
                lines.append(f"{header} (object size: {cls.size} bytes)")
                if cls.field_offsets:
                    fields = ", ".join(
                        f"{name}@{offset} ({cls.field_types.get(name, '?')})"
                        for name, offset in cls.field_offsets.items()
                    )
                    lines.append(f"    fields : {fields}")
                else:
                    lines.append("    fields : (none)")
                if cls.methods:
                    methods = ", ".join(
                        f"{m} -> {lbl}" for m, lbl in cls.methods.items()
                    )
                    lines.append(f"    vtable : {methods}")
                else:
                    lines.append("    vtable : (none)")
        if self.frame_layouts:
            if lines:
                lines.append("")
            lines.append("Stack Frame Layouts:")
            for frame in self.frame_layouts.values():
                lines.append(f"  {frame.name} ({frame.kind}, locals={frame.local_size} bytes)")
                if frame.param_offsets:
                    params = ", ".join(
                        f"{p}: [FP+{off}]" for p, off in frame.param_offsets.items()
                    )
                    lines.append(f"    params : {params}")
                if frame.local_offsets:
                    locals_str = ", ".join(
                        f"{name}: [FP-{off}]" for name, off in frame.local_offsets.items()
                    )
                    lines.append(f"    locals : {locals_str}")
        return "\n".join(lines) if lines else "(no classes or stack frames)"

    def stats(self) -> dict[str, int]:
        """Return summary counts for generated ZaraASM instructions."""
        ops = 0
        labels = 0
        directives = 0
        comments = 0
        for instr in self.instructions:
            if instr.opcode == ";":
                comments += 1
            elif instr.is_label:
                labels += 1
            elif instr.is_directive:
                directives += 1
            else:
                ops += 1
        return {
            "tac_instructions": self.source_tac_count,
            "asm_instructions": ops,
            "labels": labels,
            "directives": directives,
            "comments": comments,
            "registers": self.register_count,
            "classes": len(self.class_layouts),
            "frames": len(self.frame_layouts),
            "strings": len(self.string_pool),
            "globals": len(self.globals_map),
        }


def format_asm(instructions: Iterable[AsmInstruction]) -> str:
    """Format a sequence of ZaraASM instructions into printable text."""
    return "\n".join(instr.format() for instr in instructions)


def decode_string_literal(token: str) -> str:
    """Strip surrounding quotes and unescape a TAC string literal token."""
    inner = token[1:-1]
    out: list[str] = []
    i = 0
    escapes = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}
    while i < len(inner):
        if inner[i] == "\\" and i + 1 < len(inner):
            out.append(escapes.get(inner[i + 1], inner[i + 1]))
            i += 2
        else:
            out.append(inner[i])
            i += 1
    return "".join(out)


def is_string_literal(token: str) -> bool:
    """Return True if token is a quoted TAC string literal."""
    return len(token) >= 2 and token[0] == '"' and token[-1] == '"'


def is_int_literal(token: str) -> bool:
    """Return True if token is an integer literal."""
    if not token:
        return False
    body = token[1:] if token[0] == "-" else token
    return bool(body) and body.isdigit()


def is_float_literal(token: str) -> bool:
    """Return True if token is a floating-point literal."""
    if not token or is_int_literal(token):
        return False
    try:
        float(token)
    except ValueError:
        return False
    return "." in token or "e" in token or "E" in token


def is_literal(token: str) -> bool:
    """Return True if token is an int, float, or string literal."""
    return is_int_literal(token) or is_float_literal(token) or is_string_literal(token)


def global_label(name: str) -> str:
    """Return the ZaraASM data label for a global variable."""
    return f"g_{name}"
