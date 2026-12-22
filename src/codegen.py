"""Machine code generator: lowers Zara TAC into ZaraASM (Week 10)."""

from __future__ import annotations

from typing import Optional, Sequence, Union

from src.asm_layout import (
    collect_string_literals,
    extract_class_layouts,
    extract_frame_layouts,
    extract_globals,
)
from src.optimizer import OptimizedTACProgram, optimize_tac
from src.tac import generate_tac_from_source
from src.tac_ir import TACInstruction, TACOp, TACProgram
from src.zara_asm import (
    WORD_SIZE,
    AsmInstruction,
    AsmProgram,
    ClassLayout,
    CodeGenError,
    FrameLayout,
    format_asm,
    global_label,
    is_float_literal,
    is_int_literal,
    is_string_literal,
)

__all__ = [
    "AsmInstruction",
    "AsmProgram",
    "ClassLayout",
    "CodeGenError",
    "FrameLayout",
    "WORD_SIZE",
    "ZaraCodeGenerator",
    "format_asm",
    "generate_asm",
    "generate_asm_from_source",
]

_BINARY_MNEMONICS = {
    TACOp.MUL: "MUL",
    TACOp.DIV: "DIV",
    TACOp.SUB: "SUB",
}

_COMPARE_BRANCH = {
    TACOp.GT: "JG",
    TACOp.EQ: "JEQ",
}


class ZaraCodeGenerator:
    """Translates verified TAC quadruples into register-based ZaraASM."""

    def __init__(self) -> None:
        self._reset()

    def _reset(self) -> None:
        self._asm: list[AsmInstruction] = []
        self._globals: dict[str, str] = {}
        self._str_to_label: dict[str, str] = {}
        self._str_pool: dict[str, str] = {}
        self._classes: dict[str, ClassLayout] = {}
        self._frames: dict[str, FrameLayout] = {}
        self._current_frame: Optional[FrameLayout] = None
        self._current_class: Optional[str] = None
        self._var_types: dict[str, str] = {}
        self._pending_params: list[str] = []
        self._asm_label_counter = 0
        self._max_reg_used = 0
        self._emitted_epilogue = False

    def generate(
        self,
        tac_input: Union[TACProgram, OptimizedTACProgram, Sequence[TACInstruction]],
    ) -> AsmProgram:
        """Lower a TACProgram, OptimizedTACProgram, or TAC instruction list to ZaraASM."""
        self._reset()
        if isinstance(tac_input, (TACProgram, OptimizedTACProgram)):
            instructions: Sequence[TACInstruction] = tac_input.instructions
        else:
            instructions = tac_input

        self._classes = extract_class_layouts(instructions)
        self._globals = extract_globals(instructions)
        self._str_to_label, self._str_pool = collect_string_literals(instructions)
        self._frames = extract_frame_layouts(instructions, self._globals)

        # Partition into class headers, subprogram bodies, and top-level startup code.
        class_headers: list[TACInstruction] = []
        top_level: list[TACInstruction] = []
        subprograms: list[list[TACInstruction]] = []

        in_class = False
        active_sub: Optional[list[TACInstruction]] = None
        for instr in instructions:
            if instr.op == TACOp.CLASS_BEGIN:
                in_class = True
                class_headers.append(instr)
            elif instr.op == TACOp.CLASS_END:
                in_class = False
                class_headers.append(instr)
            elif instr.op == TACOp.FUNC_BEGIN:
                active_sub = [instr]
            elif instr.op == TACOp.FUNC_END:
                if active_sub is not None:
                    active_sub.append(instr)
                    subprograms.append(active_sub)
                    active_sub = None
            elif active_sub is not None:
                active_sub.append(instr)
            elif in_class:
                class_headers.append(instr)
            else:
                top_level.append(instr)

        self._emit_header_and_data()
        self._emit_class_metadata()

        # Emit startup / entry block so execution always begins cleanly at _start.
        has_main = any(sub and sub[0].result == "func_main" for sub in subprograms)
        self._emit_entry(top_level, has_main=has_main)

        # Emit each function and method body.
        for sub in subprograms:
            self._emit_subprogram(sub)

        return AsmProgram(
            instructions=tuple(self._asm),
            globals_map=dict(self._globals),
            string_pool=dict(self._str_pool),
            class_layouts=dict(self._classes),
            frame_layouts=dict(self._frames),
            register_count=self._max_reg_used + 1,
            source_tac_count=len(instructions),
        )

    # --- Low-level emit helpers ---

    def _emit(
        self,
        opcode: str,
        *operands: str,
        comment: str = "",
        is_label: bool = False,
        is_directive: bool = False,
    ) -> None:
        self._asm.append(
            AsmInstruction(
                opcode=opcode,
                operands=operands,
                comment=comment,
                is_label=is_label,
                is_directive=is_directive,
            )
        )

    def _comment(self, text: str) -> None:
        self._emit(";", comment=text)

    def _reg(self, index: int) -> str:
        if index > self._max_reg_used:
            self._max_reg_used = index
        return f"R{index}"

    def _new_asm_label(self, prefix: str = "asmL") -> str:
        name = f".{prefix}_{self._asm_label_counter}"
        self._asm_label_counter += 1
        return name

    # --- Sections ---

    def _emit_header_and_data(self) -> None:
        self._comment("ZaraASM output generated by Zara Compiler (Week 10)")
        self._comment("Calling convention: args pushed right-to-left; R0 holds return value")
        self._comment("Methods pass implicit 'this' at [FP+16]; explicit args start at [FP+24]")
        if self._globals or self._str_pool:
            self._emit(".data", is_directive=True)
            for name, dtype in self._globals.items():
                self._emit(".global", global_label(name), "0", comment=f"{name}: {dtype}", is_directive=True)
            for lbl, val in self._str_pool.items():
                escaped = val.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
                self._emit(".str", lbl, f'"{escaped}"', is_directive=True)
        self._emit(".text", is_directive=True)

    def _emit_class_metadata(self) -> None:
        if not self._classes:
            return
        self._comment("--- Class Layouts & VTables ---")
        for cls in self._classes.values():
            extends = f" extends {cls.superclass}" if cls.superclass else ""
            fields = ", ".join(f"{f}@{off}" for f, off in cls.field_offsets.items()) or "none"
            self._comment(f"class {cls.name}{extends} (size={cls.size}B, fields: {fields})")
            for m_name, target in cls.methods.items():
                self._emit(".method", cls.name, m_name, target, is_directive=True)

    def _emit_entry(self, top_level: list[TACInstruction], *, has_main: bool) -> None:
        self._emit("_start", is_label=True, comment="program entry")
        self._current_frame = self._frames.get("_start")
        self._current_class = None
        self._var_types = dict(self._globals)
        self._pending_params = []

        if self._current_frame and self._current_frame.local_size > 0:
            self._emit("PUSH", "FP")
            self._emit("MOV", "FP", "SP")
            self._emit("SUB", "SP", "SP", str(self._current_frame.local_size), comment="entry locals")

        for instr in top_level:
            self._lower_instruction(instr)

        if has_main:
            self._emit("CALL", "func_main", comment="invoke main()")

        if self._current_frame and self._current_frame.local_size > 0:
            self._emit("MOV", "SP", "FP")
            self._emit("POP", "FP")

        self._emit("HALT")
        self._current_frame = None

    def _emit_subprogram(self, body: list[TACInstruction]) -> None:
        header = body[0]
        label = header.result
        frame = self._frames.get(label)
        self._current_frame = frame
        self._current_class = frame.class_name if frame else None
        self._var_types = dict(self._globals)
        self._pending_params = []
        self._emitted_epilogue = False

        if self._current_class:
            self._var_types["this"] = self._current_class
            super_cls = self._classes[self._current_class].superclass if self._current_class in self._classes else None
            if super_cls:
                self._var_types["super"] = super_cls

        self._emit(label, is_label=True, comment=f"returns {header.arg1 or 'Void'}")
        # Prologue
        self._emit("PUSH", "FP")
        self._emit("MOV", "FP", "SP")
        if frame and frame.local_size > 0:
            self._emit("SUB", "SP", "SP", str(frame.local_size), comment="reserve local slots")

        for instr in body[1:-1]:
            self._lower_instruction(instr)

        # Ensure fall-through functions always clean up their stack frame.
        if not self._emitted_epilogue:
            self._emit_epilogue()

        self._emit(body[-1].result, is_label=True)
        self._current_frame = None
        self._current_class = None

    def _emit_epilogue(self) -> None:
        self._emit("MOV", "SP", "FP")
        self._emit("POP", "FP")
        self._emit("RET")
        self._emitted_epilogue = True

    # --- Operand addressing helpers ---

    def _slot_expr(self, name: str) -> Optional[str]:
        """Return the FP-relative or global address expression for a variable/temp."""
        if self._current_frame:
            if name in self._current_frame.local_offsets:
                return f"[FP-{self._current_frame.local_offsets[name]}]"
            if name in self._current_frame.param_offsets:
                return f"[FP+{self._current_frame.param_offsets[name]}]"
        if name in self._globals:
            return f"[{global_label(name)}]"
        return None

    def _resolve_field_offset(self, class_name: Optional[str], field_name: str) -> tuple[Optional[int], Optional[str]]:
        if class_name and class_name in self._classes:
            layout = self._classes[class_name]
            if field_name in layout.field_offsets:
                return layout.field_offsets[field_name], layout.field_types.get(field_name)
        # Fallback if receiver type wasn't preserved across an untyped TAC sequence.
        matches: list[tuple[int, Optional[str]]] = []
        for layout in self._classes.values():
            if field_name in layout.field_offsets:
                matches.append((layout.field_offsets[field_name], layout.field_types.get(field_name)))
        if matches:
            return matches[0]
        return None, None

    def _load_operand(self, token: str, reg_idx: int) -> str:
        """Load any TAC operand (literal, local, param, field, global, this) into R<reg_idx>."""
        reg = self._reg(reg_idx)
        if is_int_literal(token) or is_float_literal(token):
            self._emit("MOV", reg, token)
            return reg
        if is_string_literal(token):
            self._emit("LOAD_ADDR", reg, self._str_to_label[token], comment=token)
            return reg
        if token == "super":
            return self._load_operand("this", reg_idx)

        slot = self._slot_expr(token)
        if slot is not None:
            self._emit("LOAD", reg, slot, comment=token)
            return reg

        if self._current_class:
            offset, _ = self._resolve_field_offset(self._current_class, token)
            if offset is not None:
                this_slot = self._slot_expr("this")
                assert this_slot is not None
                self._emit("LOAD", reg, this_slot, comment="this")
                self._emit("LOAD", reg, f"[{reg}+{offset}]", comment=f"this.{token}")
                return reg

        self._emit("LOAD", reg, f"[{global_label(token)}]", comment=token)
        return reg

    def _store_operand(self, target: str, src_reg: str, scratch_idx: int = 3) -> None:
        """Store register src_reg into a local, param, inherited field, or global slot."""
        slot = self._slot_expr(target)
        if slot is not None:
            self._emit("STORE", slot, src_reg, comment=target)
            return

        if self._current_class:
            offset, _ = self._resolve_field_offset(self._current_class, target)
            if offset is not None:
                base = self._reg(scratch_idx)
                this_slot = self._slot_expr("this")
                assert this_slot is not None
                self._emit("LOAD", base, this_slot, comment="this")
                self._emit("STORE", f"[{base}+{offset}]", src_reg, comment=f"this.{target}")
                return

        self._emit("STORE", f"[{global_label(target)}]", src_reg, comment=target)

    def _record_type(self, name: str, dtype: Optional[str]) -> None:
        if name and dtype:
            self._var_types[name] = dtype

    # --- Instruction lowering ---

    def _lower_instruction(self, instr: TACInstruction) -> None:
        op = instr.op
        if op == TACOp.DECLARE:
            self._record_type(instr.result, instr.arg1 or instr.data_type)
            return
        if op == TACOp.RECEIVE:
            self._record_type(instr.result, instr.arg1 or instr.data_type)
            return

        # Reset epilogue flag when entering a reachable label after an early return.
        if op == TACOp.LABEL:
            self._emitted_epilogue = False
            self._emit(instr.result, is_label=True)
            return

        self._emitted_epilogue = False

        if op == TACOp.ASSIGN:
            r0 = self._load_operand(instr.arg1, 0)
            self._store_operand(instr.result, r0)
            inferred = self._var_types.get(instr.arg1) or instr.data_type
            self._record_type(instr.result, inferred)
            return

        if op in _BINARY_MNEMONICS:
            r1 = self._load_operand(instr.arg1, 1)
            r2 = self._load_operand(instr.arg2, 2)
            r0 = self._reg(0)
            self._emit(_BINARY_MNEMONICS[op], r0, r1, r2, comment=instr.format())
            self._store_operand(instr.result, r0)
            self._record_type(instr.result, instr.data_type)
            return

        if op == TACOp.NEG:
            r1 = self._load_operand(instr.arg1, 1)
            r0 = self._reg(0)
            self._emit("NEG", r0, r1, comment=instr.format())
            self._store_operand(instr.result, r0)
            self._record_type(instr.result, instr.data_type)
            return

        if op in _COMPARE_BRANCH:
            r1 = self._load_operand(instr.arg1, 1)
            r2 = self._load_operand(instr.arg2, 2)
            r0 = self._reg(0)
            l_true = self._new_asm_label("cmp_t")
            l_end = self._new_asm_label("cmp_e")
            self._emit("CMP", r1, r2, comment=instr.format())
            self._emit(_COMPARE_BRANCH[op], l_true)
            self._emit("MOV", r0, "0")
            self._emit("JMP", l_end)
            self._emit(l_true, is_label=True)
            self._emit("MOV", r0, "1")
            self._emit(l_end, is_label=True)
            self._store_operand(instr.result, r0)
            self._record_type(instr.result, "Boolean")
            return

        if op == TACOp.GOTO:
            self._emit("JMP", instr.result)
            return

        if op in (TACOp.IF_FALSE, TACOp.IF_TRUE):
            r0 = self._load_operand(instr.arg1, 0)
            self._emit("CMP", r0, "0", comment=instr.format())
            self._emit("JEQ" if op == TACOp.IF_FALSE else "JNE", instr.result)
            return

        if op == TACOp.ALLOC_ARRAY:
            r1 = self._load_operand(instr.arg1, 1)
            r0 = self._reg(0)
            self._emit("ALLOC_ARRAY", r0, r1, comment=instr.format())
            self._store_operand(instr.result, r0)
            self._record_type(instr.result, instr.data_type)
            return

        if op == TACOp.ARRAY_LOAD:
            r1 = self._load_operand(instr.arg1, 1)
            r2 = self._load_operand(instr.arg2, 2)
            r0 = self._reg(0)
            self._emit("LOAD", r0, f"[{r1}+{r2}*{WORD_SIZE}]", comment=instr.format())
            self._store_operand(instr.result, r0)
            self._record_type(instr.result, instr.data_type)
            return

        if op == TACOp.ARRAY_STORE:
            r1 = self._load_operand(instr.result, 1)
            r2 = self._load_operand(instr.arg1, 2)
            r3 = self._load_operand(instr.arg2, 3)
            self._emit("STORE", f"[{r1}+{r2}*{WORD_SIZE}]", r3, comment=instr.format())
            return

        if op == TACOp.ALLOC_STACK:
            r0 = self._reg(0)
            self._emit("ALLOC_STACK", r0, instr.arg1 or "Any", comment=instr.format())
            self._store_operand(instr.result, r0)
            self._record_type(instr.result, instr.data_type)
            return

        if op == TACOp.STACK_PUSH:
            r1 = self._load_operand(instr.arg1, 1)
            r2 = self._load_operand(instr.arg2, 2)
            self._emit("STACK_PUSH", r1, r2, comment=instr.format())
            return

        if op in (TACOp.STACK_POP, TACOp.STACK_PEEK, TACOp.STACK_EMPTY):
            mnemonic = {
                TACOp.STACK_POP: "STACK_POP",
                TACOp.STACK_PEEK: "STACK_PEEK",
                TACOp.STACK_EMPTY: "STACK_EMPTY",
            }[op]
            r1 = self._load_operand(instr.arg1, 1)
            r0 = self._reg(0)
            self._emit(mnemonic, r0, r1, comment=instr.format())
            self._store_operand(instr.result, r0)
            self._record_type(instr.result, instr.data_type)
            return

        if op == TACOp.NEW_OBJ:
            cls_name = instr.arg1
            argc = int(instr.arg2 or "0")
            args = self._consume_params(argc)
            for arg in reversed(args):
                r = self._load_operand(arg, 0)
                self._emit("PUSH", r, comment=f"ctor arg {arg}")
            layout = self._classes.get(cls_name)
            size = layout.size if layout else 0
            r0 = self._reg(0)
            self._emit("ALLOC_OBJ", r0, cls_name, str(size), comment=instr.format())
            if argc > 0:
                self._emit("ADD", "SP", "SP", str(argc * WORD_SIZE), comment="clean ctor args")
            self._store_operand(instr.result, r0)
            self._record_type(instr.result, cls_name)
            return

        if op == TACOp.MEMBER_LOAD:
            obj_type = self._var_types.get(instr.arg1)
            offset, f_type = self._resolve_field_offset(obj_type, instr.arg2)
            if offset is None:
                raise CodeGenError(f"Cannot resolve field '{instr.arg2}' on '{instr.arg1}' ({obj_type}).")
            r1 = self._load_operand(instr.arg1, 1)
            r0 = self._reg(0)
            self._emit("LOAD", r0, f"[{r1}+{offset}]", comment=instr.format())
            self._store_operand(instr.result, r0)
            self._record_type(instr.result, f_type or instr.data_type)
            return

        if op == TACOp.MEMBER_STORE:
            obj_type = self._var_types.get(instr.result)
            offset, _ = self._resolve_field_offset(obj_type, instr.arg1)
            if offset is None:
                raise CodeGenError(f"Cannot resolve field '{instr.arg1}' on '{instr.result}' ({obj_type}).")
            r1 = self._load_operand(instr.result, 1)
            r2 = self._load_operand(instr.arg2, 2)
            self._emit("STORE", f"[{r1}+{offset}]", r2, comment=instr.format())
            return

        if op == TACOp.PARAM:
            self._pending_params.append(instr.arg1)
            return

        if op == TACOp.CALL:
            argc = int(instr.arg2 or "0")
            args = self._consume_params(argc)
            for arg in reversed(args):
                r = self._load_operand(arg, 0)
                self._emit("PUSH", r, comment=f"arg {arg}")
            self._emit("CALL", f"func_{instr.arg1}", comment=instr.format())
            if argc > 0:
                self._emit("ADD", "SP", "SP", str(argc * WORD_SIZE), comment="clean args")
            if instr.result:
                self._store_operand(instr.result, self._reg(0))
                self._record_type(instr.result, instr.data_type)
            return

        if op == TACOp.CALL_METHOD:
            receiver, _, method = instr.arg1.partition(".")
            argc = int(instr.arg2 or "0")
            args = self._consume_params(argc)
            for arg in reversed(args):
                r = self._load_operand(arg, 0)
                self._emit("PUSH", r, comment=f"arg {arg}")
            r_this = self._load_operand(receiver, 0)
            self._emit("PUSH", r_this, comment=f"this = {receiver}")

            if receiver == "super" and self._current_class in self._classes:
                super_name = self._classes[self._current_class].superclass
                target = self._classes[super_name].methods.get(method) if super_name in self._classes else None
                if not target:
                    raise CodeGenError(f"Cannot resolve super method '{method}' for class '{self._current_class}'.")
                self._emit("CALL", target, comment=f"super.{method}()")
            else:
                recv_type = self._var_types.get(receiver)
                static_target = (
                    self._classes[recv_type].methods.get(method, "")
                    if recv_type in self._classes
                    else ""
                )
                hint = f"static hint: {static_target}" if static_target else instr.format()
                self._emit("CALL_VIRTUAL", method, comment=hint)

            self._emit("ADD", "SP", "SP", str((argc + 1) * WORD_SIZE), comment="clean args + this")
            if instr.result:
                self._store_operand(instr.result, self._reg(0))
                self._record_type(instr.result, instr.data_type)
            return

        if op == TACOp.RETURN:
            if instr.arg1:
                self._load_operand(instr.arg1, 0)
            self._emit_epilogue()
            return

        raise CodeGenError(f"Unsupported TAC opcode '{op.value}' during code generation.")

    def _consume_params(self, count: int) -> list[str]:
        if len(self._pending_params) < count:
            raise CodeGenError(f"Call expects {count} param(s), only {len(self._pending_params)} buffered.")
        if count == 0:
            return []
        args = self._pending_params[-count:]
        del self._pending_params[-count:]
        return args


def generate_asm(
    tac_input: Union[TACProgram, OptimizedTACProgram, Sequence[TACInstruction]],
) -> AsmProgram:
    """Lower a TAC program (raw or optimized) into ZaraASM."""
    return ZaraCodeGenerator().generate(tac_input)


def generate_asm_from_source(
    source: str,
    *,
    optimize: bool = False,
    run_semantic_check: bool = True,
) -> AsmProgram:
    """Compile Zara source code all the way to ZaraASM."""
    tac_prog = generate_tac_from_source(source, run_semantic_check=run_semantic_check, verify=True)
    if optimize:
        opt_prog = optimize_tac(tac_prog, verify=True)
        return generate_asm(opt_prog)
    return generate_asm(tac_prog)
