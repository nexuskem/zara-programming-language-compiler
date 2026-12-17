"""Three-Address Code (TAC) data structures and output formatters (Week 7)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from src.parser import Program


class TACError(Exception):
    """Raised when TAC generation or strict verification fails."""


class TACOp(str, Enum):
    """Supported Three-Address Code instruction opcodes."""

    DECLARE = "declare"
    RECEIVE = "receive"
    ASSIGN = "="
    MUL = "*"
    DIV = "/"
    SUB = "-"
    GT = ">"
    EQ = "=="
    NEG = "uminus"
    ALLOC_ARRAY = "alloc_array"
    ARRAY_LOAD = "arr_load"
    ARRAY_STORE = "arr_store"
    ALLOC_STACK = "alloc_stack"
    STACK_PUSH = "stack_push"
    STACK_POP = "stack_pop"
    STACK_PEEK = "stack_peek"
    STACK_EMPTY = "stack_empty"
    NEW_OBJ = "new"
    MEMBER_LOAD = "member_load"
    MEMBER_STORE = "member_store"
    LABEL = "label"
    GOTO = "goto"
    IF_FALSE = "ifFalse"
    IF_TRUE = "if"
    PARAM = "param"
    CALL = "call"
    CALL_METHOD = "call_method"
    RETURN = "return"
    CLASS_BEGIN = "class_begin"
    CLASS_END = "class_end"
    FUNC_BEGIN = "func_begin"
    FUNC_END = "func_end"


JUMP_OPS = frozenset({TACOp.GOTO, TACOp.IF_FALSE, TACOp.IF_TRUE})
LABEL_DEF_OPS = frozenset({TACOp.LABEL, TACOp.FUNC_BEGIN, TACOp.FUNC_END})


@dataclass(frozen=True)
class TACInstruction:
    """Single Three-Address Code instruction in quadruple form."""

    op: TACOp
    arg1: str = ""
    arg2: str = ""
    result: str = ""
    data_type: Optional[str] = None
    line: int = 0
    column: int = 0

    def is_label_def(self) -> bool:
        """Return True if this instruction defines a branch, subprogram, or class header."""
        return self.op in LABEL_DEF_OPS or self.op in (TACOp.CLASS_BEGIN, TACOp.CLASS_END)

    def format(self) -> str:
        """Render this instruction in readable Three-Address Code syntax."""
        op, a1, a2, res = self.op, self.arg1, self.arg2, self.result
        if op in (TACOp.DECLARE, TACOp.RECEIVE):
            return f"{op.value} {res} : {a1}"
        if op == TACOp.ASSIGN:
            return f"{res} = {a1}"
        if op in (TACOp.MUL, TACOp.DIV, TACOp.SUB, TACOp.GT, TACOp.EQ):
            return f"{res} = {a1} {op.value} {a2}"
        if op == TACOp.NEG:
            return f"{res} = -{a1}"
        if op == TACOp.ALLOC_ARRAY:
            return f"{res} = alloc_array {a1}"
        if op == TACOp.ARRAY_LOAD:
            return f"{res} = {a1}[{a2}]"
        if op == TACOp.ARRAY_STORE:
            return f"{res}[{a1}] = {a2}"
        if op == TACOp.ALLOC_STACK:
            return f"{res} = alloc_stack {a1}" if a1 else f"{res} = alloc_stack"
        if op == TACOp.STACK_PUSH:
            return f"stack_push {a1}, {a2}"
        if op in (TACOp.STACK_POP, TACOp.STACK_PEEK, TACOp.STACK_EMPTY):
            return f"{res} = {op.value} {a1}"
        if op == TACOp.NEW_OBJ:
            return f"{res} = new {a1}, {a2}"
        if op == TACOp.MEMBER_LOAD:
            return f"{res} = {a1}.{a2}"
        if op == TACOp.MEMBER_STORE:
            return f"{res}.{a1} = {a2}"
        if op in LABEL_DEF_OPS:
            return f"{res}:"
        if op == TACOp.CLASS_BEGIN:
            return f"class {res} extends {a1}:" if a1 else f"class {res}:"
        if op == TACOp.CLASS_END:
            return f"end_class {res}:"
        if op == TACOp.GOTO:
            return f"goto {res}"
        if op in (TACOp.IF_FALSE, TACOp.IF_TRUE):
            return f"{op.value} {a1} goto {res}"
        if op == TACOp.PARAM:
            return f"param {a1}"
        if op == TACOp.CALL:
            return f"{res} = call {a1}, {a2}" if res else f"call {a1}, {a2}"
        if op == TACOp.CALL_METHOD:
            receiver, _, method = a1.partition(".")
            return f"{res} = call_method {receiver}, {method}, {a2}" if res else f"call_method {receiver}, {method}, {a2}"
        if op == TACOp.RETURN:
            return f"return {a1}" if a1 else "return"
        return f"{op.value} {a1} {a2} {res}".strip()


@dataclass(frozen=True)
class JumpTargetRecord:
    """Verification record for a single control-flow jump instruction."""

    instr_index: int
    op: str
    condition: str
    target_label: str
    target_index: int
    scope_name: str
    verified: bool


@dataclass(frozen=True)
class TACVerificationResult:
    """Outcome of verifying generated Three-Address Code instructions."""

    is_valid: bool
    errors: tuple[str, ...]
    warnings: tuple[str, ...]
    defined_labels: dict[str, int]
    jump_targets: tuple[JumpTargetRecord, ...]
    instruction_counts: dict[str, int]


@dataclass(frozen=True)
class TACSubprogram:
    """TAC slice belonging to a single function or method."""

    name: str
    kind: str
    entry_label: str
    exit_label: str
    return_type: str
    parameters: tuple[tuple[str, str], ...]
    instructions: tuple[TACInstruction, ...]
    class_name: Optional[str] = None


@dataclass(frozen=True)
class TACProgram:
    """Complete Three-Address Code intermediate representation for a Zara program."""

    program: Program
    instructions: tuple[TACInstruction, ...]
    subprograms: tuple[TACSubprogram, ...]
    temp_count: int
    label_count: int
    verification: TACVerificationResult

    def format_tac(self) -> str:
        """Format the TAC instruction stream with unindented labels and headers."""
        return format_tac(self.instructions)

    def format_quadruples(self) -> str:
        """Format the TAC instructions as a numbered quadruple table."""
        return format_quadruples(self.instructions)

    def format_verification(self) -> str:
        """Format jump-target verification results and instruction statistics."""
        return format_verification(self.verification)


def format_tac(instructions: tuple[TACInstruction, ...] | list[TACInstruction]) -> str:
    """Format TAC instructions with unindented labels/headers."""
    return "\n".join(i.format() if i.is_label_def() else f"    {i.format()}" for i in instructions)


def format_quadruples(instructions: tuple[TACInstruction, ...] | list[TACInstruction]) -> str:
    """Format TAC instructions as an indexed quadruple table."""
    if not instructions:
        return "(no TAC instructions)"
    header = f"{'Idx':>3} | {'Op':<12} | {'Arg1':<18} | {'Arg2':<12} | {'Result':<20} | {'Type'}"
    lines = [header, "-" * len(header)]
    for idx, i in enumerate(instructions):
        lines.append(f"{idx:>3} | {i.op.value:<12} | {i.arg1:<18} | {i.arg2:<12} | {i.result:<20} | {i.data_type or '-'}")
    return "\n".join(lines)


def format_verification(verification: TACVerificationResult) -> str:
    """Format jump-target verification table and instruction summary."""
    status = "VALID" if verification.is_valid else "INVALID"
    lines = [f"Verification Status: {status} ({len(verification.defined_labels)} label(s), {len(verification.jump_targets)} jump(s))"]
    if verification.jump_targets:
        lines.append("Jump Targets:")
        for rec in verification.jump_targets:
            cond = f" ({rec.condition})" if rec.condition else ""
            tgt = f"idx {rec.target_index}" if rec.target_index >= 0 else "UNDEFINED"
            lines.append(f"  [{'OK' if rec.verified else 'ERR'}] idx {rec.instr_index:>3} {rec.op}{cond} -> {rec.target_label} ({tgt}) in {rec.scope_name}")
    if verification.warnings:
        lines.extend(["Warnings:", *(f"  - {w}" for w in verification.warnings)])
    if verification.errors:
        lines.extend(["Errors:", *(f"  - {e}" for e in verification.errors)])
    return "\n".join(lines)
