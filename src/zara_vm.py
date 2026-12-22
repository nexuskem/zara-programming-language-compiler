"""Lightweight virtual machine for executing and verifying ZaraASM (Week 10)."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Optional

from src.zara_asm import WORD_SIZE, AsmProgram

_FP_ADDR_RE = re.compile(r"^\[FP([+-]\d+)\]$")
_FIELD_ADDR_RE = re.compile(r"^\[(R\d+)\+(\d+)\]$")
_INDEX_ADDR_RE = re.compile(r"^\[(R\d+)\+(R\d+)\*(\d+)\]$")
_GLOBAL_ADDR_RE = re.compile(r"^\[([A-Za-z_][A-Za-z0-9_]*)\]$")


class VMRuntimeError(Exception):
    """Raised when ZaraASM execution encounters an invalid instruction or state."""


@dataclass
class _HeapObject:
    class_name: str
    slots: dict[int, Any]


@dataclass(frozen=True)
class VMResult:
    """Final machine state returned after executing a ZaraASM program."""

    return_value: Any
    steps: int
    registers: dict[str, Any]
    globals_state: dict[str, Any]


def _parse_immediate(token: str) -> Any:
    if token.startswith("-") and token[1:].isdigit():
        return int(token)
    if token.isdigit():
        return int(token)
    try:
        return float(token)
    except ValueError:
        return token


class ZaraVM:
    """Executes a lowered AsmProgram using virtual registers, memory stack, and heap."""

    def __init__(self, program: AsmProgram, *, max_steps: int = 50_000) -> None:
        self.program = program
        self.max_steps = max_steps

    def run(self, entry_label: str = "_start") -> VMResult:
        """Execute from entry_label until HALT and return the final VMResult."""
        exec_instrs = [
            ins
            for ins in self.program.instructions
            if ins.opcode != ";" and not ins.is_directive
        ]
        labels: dict[str, int] = {}
        for idx, ins in enumerate(exec_instrs):
            if ins.is_label:
                labels[ins.opcode] = idx

        if entry_label not in labels:
            raise VMRuntimeError(f"Entry label '{entry_label}' not found in ZaraASM program.")

        # Build vtable map from class layouts.
        vtables: dict[str, dict[str, str]] = {
            name: dict(layout.methods) for name, layout in self.program.class_layouts.items()
        }

        regs: dict[str, Any] = {f"R{i}": 0 for i in range(max(4, self.program.register_count))}
        globals_mem: dict[str, Any] = {f"g_{name}": 0 for name in self.program.globals_map}
        string_mem: dict[str, str] = dict(self.program.string_pool)

        # Stack grows downward by WORD_SIZE bytes per slot; address -> value map keeps indexing exact.
        stack_base = 1_000_000
        sp = stack_base
        fp = stack_base
        stack_mem: dict[int, Any] = {}

        flag_gt = False
        flag_eq = False

        def _get_reg(name: str) -> Any:
            if name == "SP":
                return sp
            if name == "FP":
                return fp
            return regs.get(name, 0)

        def _set_reg(name: str, value: Any) -> None:
            nonlocal sp, fp
            if name == "SP":
                sp = int(value)
            elif name == "FP":
                fp = int(value)
            else:
                regs[name] = value

        def _push(value: Any) -> None:
            nonlocal sp
            sp -= WORD_SIZE
            stack_mem[sp] = value

        def _pop() -> Any:
            nonlocal sp
            if sp >= stack_base:
                raise VMRuntimeError("Stack underflow during POP/RET.")
            val = stack_mem.pop(sp, 0)
            sp += WORD_SIZE
            return val

        def _read_mem(expr: str) -> Any:
            m = _FP_ADDR_RE.match(expr)
            if m:
                return stack_mem.get(fp + int(m.group(1)), 0)
            m = _INDEX_ADDR_RE.match(expr)
            if m:
                arr = _get_reg(m.group(1))
                idx = int(_get_reg(m.group(2)))
                if not isinstance(arr, list):
                    raise VMRuntimeError(f"Expected array for indexed load '{expr}', got {type(arr).__name__}.")
                return arr[idx]
            m = _FIELD_ADDR_RE.match(expr)
            if m:
                obj = _get_reg(m.group(1))
                off = int(m.group(2))
                if not isinstance(obj, _HeapObject):
                    raise VMRuntimeError(f"Expected object for field load '{expr}', got {type(obj).__name__}.")
                return obj.slots.get(off, 0)
            m = _GLOBAL_ADDR_RE.match(expr)
            if m:
                return globals_mem.get(m.group(1), 0)
            raise VMRuntimeError(f"Invalid memory operand '{expr}'.")

        def _write_mem(expr: str, value: Any) -> None:
            m = _FP_ADDR_RE.match(expr)
            if m:
                stack_mem[fp + int(m.group(1))] = value
                return
            m = _INDEX_ADDR_RE.match(expr)
            if m:
                arr = _get_reg(m.group(1))
                idx = int(_get_reg(m.group(2)))
                if not isinstance(arr, list):
                    raise VMRuntimeError(f"Expected array for indexed store '{expr}', got {type(arr).__name__}.")
                arr[idx] = value
                return
            m = _FIELD_ADDR_RE.match(expr)
            if m:
                obj = _get_reg(m.group(1))
                off = int(m.group(2))
                if not isinstance(obj, _HeapObject):
                    raise VMRuntimeError(f"Expected object for field store '{expr}', got {type(obj).__name__}.")
                obj.slots[off] = value
                return
            m = _GLOBAL_ADDR_RE.match(expr)
            if m:
                globals_mem[m.group(1)] = value
                return
            raise VMRuntimeError(f"Invalid memory operand '{expr}'.")

        def _val_of(tok: str) -> Any:
            if tok == "SP":
                return sp
            if tok == "FP":
                return fp
            if tok in regs:
                return regs[tok]
            return _parse_immediate(tok)

        pc = labels[entry_label]
        steps = 0

        while 0 <= pc < len(exec_instrs):
            if steps >= self.max_steps:
                raise VMRuntimeError(f"Execution exceeded {self.max_steps} steps (possible infinite loop).")
            ins = exec_instrs[pc]
            if ins.is_label:
                pc += 1
                continue

            steps += 1
            op = ins.opcode
            args = ins.operands

            if op == "HALT":
                break
            if op == "MOV":
                _set_reg(args[0], _val_of(args[1]))
            elif op == "LOAD_ADDR":
                if args[1] not in string_mem:
                    raise VMRuntimeError(f"Unknown string label '{args[1]}'.")
                _set_reg(args[0], string_mem[args[1]])
            elif op == "LOAD":
                _set_reg(args[0], _read_mem(args[1]))
            elif op == "STORE":
                _write_mem(args[0], _val_of(args[1]))
            elif op == "PUSH":
                _push(_val_of(args[0]))
            elif op == "POP":
                _set_reg(args[0], _pop())
            elif op == "ADD":
                _set_reg(args[0], _val_of(args[1]) + _val_of(args[2]))
            elif op == "SUB":
                _set_reg(args[0], _val_of(args[1]) - _val_of(args[2]))
            elif op == "MUL":
                _set_reg(args[0], _val_of(args[1]) * _val_of(args[2]))
            elif op == "DIV":
                left, right = _val_of(args[1]), _val_of(args[2])
                if float(right) == 0.0:
                    raise VMRuntimeError("Division by zero in ZaraASM VM.")
                if isinstance(left, int) and isinstance(right, int):
                    _set_reg(args[0], int(left / right))
                else:
                    _set_reg(args[0], float(left) / float(right))
            elif op == "NEG":
                _set_reg(args[0], -_val_of(args[1]))
            elif op == "CMP":
                left, right = _val_of(args[0]), _val_of(args[1])
                flag_eq = left == right
                flag_gt = (left > right) if isinstance(left, (int, float)) and isinstance(right, (int, float)) else False
            elif op == "JMP":
                pc = labels[args[0]]
                continue
            elif op == "JG":
                if flag_gt:
                    pc = labels[args[0]]
                    continue
            elif op == "JEQ":
                if flag_eq:
                    pc = labels[args[0]]
                    continue
            elif op == "JNE":
                if not flag_eq:
                    pc = labels[args[0]]
                    continue
            elif op == "ALLOC_ARRAY":
                size = int(_val_of(args[1]))
                _set_reg(args[0], [0] * size)
            elif op == "ALLOC_STACK":
                _set_reg(args[0], [])
            elif op == "STACK_PUSH":
                _val_of(args[0]).append(_val_of(args[1]))
            elif op == "STACK_POP":
                st = _val_of(args[1])
                if not st:
                    raise VMRuntimeError("Cannot pop from empty stack.")
                _set_reg(args[0], st.pop())
            elif op == "STACK_PEEK":
                st = _val_of(args[1])
                if not st:
                    raise VMRuntimeError("Cannot peek empty stack.")
                _set_reg(args[0], st[-1])
            elif op == "STACK_EMPTY":
                _set_reg(args[0], 1 if len(_val_of(args[1])) == 0 else 0)
            elif op == "ALLOC_OBJ":
                cls_name = args[1]
                size_bytes = int(args[2])
                num_slots = size_bytes // WORD_SIZE
                _set_reg(args[0], _HeapObject(cls_name, {i * WORD_SIZE: 0 for i in range(num_slots)}))
            elif op == "CALL":
                target = args[0]
                if target not in labels:
                    raise VMRuntimeError(f"Call target '{target}' not found.")
                _push(pc + 1)
                pc = labels[target]
                continue
            elif op == "CALL_VIRTUAL":
                method_name = args[0]
                receiver = stack_mem.get(sp)
                if not isinstance(receiver, _HeapObject):
                    raise VMRuntimeError(
                        f"CALL_VIRTUAL '{method_name}' expects object receiver at [SP], got {type(receiver).__name__}."
                    )
                table = vtables.get(receiver.class_name, {})
                target = table.get(method_name)
                if not target or target not in labels:
                    raise VMRuntimeError(
                        f"Method '{method_name}' not found on class '{receiver.class_name}'."
                    )
                _push(pc + 1)
                pc = labels[target]
                continue
            elif op == "RET":
                pc = int(_pop())
                continue
            else:
                raise VMRuntimeError(f"Unsupported ZaraASM opcode '{op}'.")

            pc += 1

        clean_globals = {name: globals_mem.get(f"g_{name}", 0) for name in self.program.globals_map}
        return VMResult(
            return_value=regs.get("R0", 0),
            steps=steps,
            registers=dict(regs),
            globals_state=clean_globals,
        )


def run_asm(program: AsmProgram, *, entry_label: str = "_start", max_steps: int = 50_000) -> VMResult:
    """Convenience helper to execute a ZaraASM program on ZaraVM."""
    return ZaraVM(program, max_steps=max_steps).run(entry_label=entry_label)
