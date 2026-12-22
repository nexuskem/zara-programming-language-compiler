"""Layout analysis for ZaraASM code generation (Week 10).

Extracts class field offsets, inherited method dispatch tables (vtables),
global variables, interned string literals, and per-subprogram stack frames
from a Three-Address Code (TAC) instruction stream.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

from src.tac_ir import TACInstruction, TACOp
from src.zara_asm import (
    WORD_SIZE,
    ClassLayout,
    CodeGenError,
    FrameLayout,
    decode_string_literal,
    is_literal,
    is_string_literal,
)


@dataclass
class _RawClassInfo:
    name: str
    superclass: Optional[str]
    fields: list[tuple[str, str]]
    methods: dict[str, str]  # method_name -> TAC entry label


def _split_method_label(label: str, class_name: Optional[str]) -> str:
    """Recover the short method name from a TAC label like 'method_Dog_speak'."""
    if class_name:
        prefix = f"method_{class_name}_"
        if label.startswith(prefix):
            return label[len(prefix) :]
    if label.startswith("method_"):
        return label[len("method_") :]
    return label


def extract_class_layouts(instructions: Sequence[TACInstruction]) -> dict[str, ClassLayout]:
    """Build field offset maps and inherited vtables for all classes in TAC."""
    raw_classes: dict[str, _RawClassInfo] = {}
    current_class: Optional[_RawClassInfo] = None
    in_method = False

    for instr in instructions:
        if instr.op == TACOp.CLASS_BEGIN:
            current_class = _RawClassInfo(
                name=instr.result,
                superclass=instr.arg1 or None,
                fields=[],
                methods={},
            )
            raw_classes[current_class.name] = current_class
            in_method = False
        elif instr.op == TACOp.CLASS_END:
            current_class = None
            in_method = False
        elif current_class is not None:
            if instr.op == TACOp.FUNC_BEGIN:
                in_method = True
                m_name = _split_method_label(instr.result, current_class.name)
                current_class.methods[m_name] = instr.result
            elif instr.op == TACOp.FUNC_END:
                in_method = False
            elif instr.op == TACOp.DECLARE and not in_method:
                current_class.fields.append((instr.result, instr.arg1 or instr.data_type or "Unknown"))

    resolved: dict[str, ClassLayout] = {}
    visiting: set[str] = set()

    def _resolve(name: str) -> ClassLayout:
        if name in resolved:
            return resolved[name]
        if name in visiting:
            raise CodeGenError(f"Cyclic inheritance detected while laying out class '{name}'.")
        raw = raw_classes[name]
        visiting.add(name)

        field_offsets: dict[str, int] = {}
        field_types: dict[str, str] = {}
        methods: dict[str, str] = {}
        if raw.superclass and raw.superclass in raw_classes:
            parent = _resolve(raw.superclass)
            field_offsets.update(parent.field_offsets)
            field_types.update(parent.field_types)
            methods.update(parent.methods)

        next_offset = len(field_offsets) * WORD_SIZE
        for fname, ftype in raw.fields:
            if fname not in field_offsets:
                field_offsets[fname] = next_offset
                next_offset += WORD_SIZE
            field_types[fname] = ftype

        # Subclass methods override matching parent entries while keeping inherited ones.
        methods.update(raw.methods)

        layout = ClassLayout(
            name=raw.name,
            superclass=raw.superclass,
            own_fields=tuple(raw.fields),
            field_offsets=field_offsets,
            field_types=field_types,
            methods=methods,
            size=len(field_offsets) * WORD_SIZE,
        )
        visiting.remove(name)
        resolved[name] = layout
        return layout

    for class_name in raw_classes:
        _resolve(class_name)

    return resolved


def extract_globals(instructions: Sequence[TACInstruction]) -> dict[str, str]:
    """Collect global variable declarations outside classes and subprograms."""
    globals_map: dict[str, str] = {}
    in_class = False
    in_func = False
    for instr in instructions:
        if instr.op == TACOp.CLASS_BEGIN:
            in_class = True
        elif instr.op == TACOp.CLASS_END:
            in_class = False
        elif instr.op == TACOp.FUNC_BEGIN:
            in_func = True
        elif instr.op == TACOp.FUNC_END:
            in_func = False
        elif not in_class and not in_func and instr.op == TACOp.DECLARE and instr.result:
            globals_map[instr.result] = instr.arg1 or instr.data_type or "Unknown"
    return globals_map


def collect_string_literals(instructions: Sequence[TACInstruction]) -> tuple[dict[str, str], dict[str, str]]:
    """Intern all TAC string literals.

    Returns ``(token_to_label, label_to_value)``.
    """
    token_to_label: dict[str, str] = {}
    label_to_value: dict[str, str] = {}

    for instr in instructions:
        for tok in (instr.arg1, instr.arg2, instr.result):
            if is_string_literal(tok) and tok not in token_to_label:
                lbl = f"str_{len(token_to_label)}"
                token_to_label[tok] = lbl
                label_to_value[lbl] = decode_string_literal(tok)

    return token_to_label, label_to_value


def _local_names_written(instr: TACInstruction) -> list[str]:
    """Return local variable or temporary names defined by an instruction."""
    op = instr.op
    if op == TACOp.DECLARE:
        return [instr.result] if instr.result else []
    if op in (
        TACOp.ASSIGN,
        TACOp.MUL,
        TACOp.DIV,
        TACOp.SUB,
        TACOp.GT,
        TACOp.EQ,
        TACOp.NEG,
        TACOp.ALLOC_ARRAY,
        TACOp.ARRAY_LOAD,
        TACOp.ALLOC_STACK,
        TACOp.STACK_POP,
        TACOp.STACK_PEEK,
        TACOp.STACK_EMPTY,
        TACOp.NEW_OBJ,
        TACOp.MEMBER_LOAD,
        TACOp.CALL,
        TACOp.CALL_METHOD,
    ):
        return [instr.result] if instr.result else []
    return []


def extract_frame_layouts(
    instructions: Sequence[TACInstruction],
    globals_map: dict[str, str],
) -> dict[str, FrameLayout]:
    """Compute FP-relative parameter and local offsets for each subprogram and _start."""
    frames: dict[str, FrameLayout] = {}
    current_class: Optional[str] = None
    in_func = False
    func_name = ""
    func_class: Optional[str] = None
    params: list[str] = []
    locals_seen: list[str] = []
    locals_set: set[str] = set()
    start_locals: list[str] = []
    start_locals_set: set[str] = set()

    def _add_local(target_list: list[str], target_set: set[str], name: str) -> None:
        if not name or is_literal(name) or name in ("this", "super"):
            return
        if name in target_set:
            return
        target_set.add(name)
        target_list.append(name)

    def _finish_frame() -> None:
        is_method = func_name.startswith("method_")
        param_offsets: dict[str, int] = {}
        next_param_off = 2 * WORD_SIZE  # [FP+0]=saved FP, [FP+8]=ret addr
        if is_method:
            param_offsets["this"] = next_param_off
            next_param_off += WORD_SIZE
        for p in params:
            param_offsets[p] = next_param_off
            next_param_off += WORD_SIZE

        local_offsets: dict[str, int] = {}
        next_local_off = WORD_SIZE
        for name in locals_seen:
            if name in param_offsets or name in globals_map:
                continue
            local_offsets[name] = next_local_off
            next_local_off += WORD_SIZE

        frames[func_name] = FrameLayout(
            name=func_name,
            kind="method" if is_method else "function",
            class_name=func_class if is_method else None,
            params=tuple(params),
            param_offsets=param_offsets,
            local_offsets=local_offsets,
            local_size=len(local_offsets) * WORD_SIZE,
        )

    for instr in instructions:
        if instr.op == TACOp.CLASS_BEGIN:
            current_class = instr.result
        elif instr.op == TACOp.CLASS_END:
            current_class = None
        elif instr.op == TACOp.FUNC_BEGIN:
            in_func = True
            func_name = instr.result
            func_class = current_class
            params = []
            locals_seen = []
            locals_set = set()
        elif instr.op == TACOp.FUNC_END:
            if in_func:
                _finish_frame()
            in_func = False
            func_name = ""
            func_class = None
        elif in_func:
            if instr.op == TACOp.RECEIVE:
                params.append(instr.result)
            else:
                for written in _local_names_written(instr):
                    _add_local(locals_seen, locals_set, written)
        elif current_class is None:
            for written in _local_names_written(instr):
                if written not in globals_map:
                    _add_local(start_locals, start_locals_set, written)

    if start_locals:
        local_offsets = {name: (idx + 1) * WORD_SIZE for idx, name in enumerate(start_locals)}
        frames["_start"] = FrameLayout(
            name="_start",
            kind="entry",
            class_name=None,
            params=(),
            param_offsets={},
            local_offsets=local_offsets,
            local_size=len(local_offsets) * WORD_SIZE,
        )

    return frames
