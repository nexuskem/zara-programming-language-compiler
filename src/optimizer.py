"""Week 8 TAC code optimizer: constant folding, dead code elimination, and LICM."""

from __future__ import annotations

from dataclasses import dataclass
import difflib
import re
from typing import Optional

from src.cfg import BasicBlock, ControlFlowGraph, NaturalLoop, build_cfg
from src.tac_ir import (
    JUMP_OPS,
    TACInstruction,
    TACOp,
    TACProgram,
    TACVerificationResult,
    format_tac,
    format_verification,
)
from src.tac_verifier import verify_tac

_INT_LITERAL_RE = re.compile(r"^-?\d+$")
_FLOAT_LITERAL_RE = re.compile(r"^-?\d+\.\d+(?:[eE][+-]?\d+)?$")
_TEMP_RE = re.compile(r"^t\d+$")
_AUTO_LABEL_RE = re.compile(r"^L(\d+)$")

_PURE_SCALAR_OPS = frozenset({
    TACOp.ASSIGN,
    TACOp.MUL,
    TACOp.DIV,
    TACOp.SUB,
    TACOp.GT,
    TACOp.EQ,
    TACOp.NEG,
})

_BINARY_ARITH_LOGIC_OPS = frozenset({
    TACOp.MUL,
    TACOp.DIV,
    TACOp.SUB,
    TACOp.GT,
    TACOp.EQ,
})

_SIDE_EFFECT_OPS = frozenset({
    TACOp.ALLOC_ARRAY,
    TACOp.ARRAY_STORE,
    TACOp.ALLOC_STACK,
    TACOp.STACK_PUSH,
    TACOp.STACK_POP,
    TACOp.NEW_OBJ,
    TACOp.MEMBER_STORE,
    TACOp.CALL,
    TACOp.CALL_METHOD,
    TACOp.PARAM,
    TACOp.RETURN,
})


@dataclass(frozen=True)
class OptimizationChange:
    """Audit record describing a single optimization transformation."""

    iteration: int
    pass_name: str  # "constant_folding", "dead_code_elimination", "licm"
    scope: str
    detail: str
    before: str = ""
    after: str = ""


@dataclass(frozen=True)
class OptimizationStats:
    """Quantitative summary comparing unoptimized and optimized TAC."""

    before_count: int
    after_count: int
    removed_count: int
    reduction_percent: float
    constant_folds: int
    dead_code_removed: int
    unreachable_removed: int
    licm_hoisted: int
    iterations: int
    before_blocks: int
    after_blocks: int
    loops_detected: int


@dataclass(frozen=True)
class OptimizedTACProgram:
    """Result of optimizing a Week 7 TACProgram."""

    original: TACProgram
    instructions: tuple[TACInstruction, ...]
    cfg_before: ControlFlowGraph
    cfg_after: ControlFlowGraph
    changes: tuple[OptimizationChange, ...]
    stats: OptimizationStats
    verification: TACVerificationResult

    def format_tac(self) -> str:
        """Format the optimized TAC instruction stream."""
        return format_tac(self.instructions)

    def format_diff(self) -> str:
        """Return a unified before/after diff comparing Week 7 and Week 8 TAC."""
        before_lines = self.original.format_tac().splitlines()
        after_lines = self.format_tac().splitlines()
        diff = list(
            difflib.unified_diff(
                before_lines,
                after_lines,
                fromfile="before (Week 7 TAC)",
                tofile="after (Week 8 Optimized TAC)",
                lineterm="",
            )
        )
        if not diff:
            return "(no changes between Week 7 and optimized TAC)"
        return "\n".join(diff)

    def format_blocks(self, *, after: bool = False) -> str:
        """Format basic blocks and natural loops before or after optimization."""
        return (self.cfg_after if after else self.cfg_before).format_blocks()

    def format_changes(self) -> str:
        """Format the ordered log of applied optimization transformations."""
        if not self.changes:
            return "(no optimizations applied)"
        lines: list[str] = []
        for idx, ch in enumerate(self.changes, 1):
            if ch.before and ch.after:
                body = f"{ch.before}  ==>  {ch.after}"
            elif ch.before:
                body = f"removed '{ch.before}'"
            else:
                body = ch.after
            lines.append(
                f"  {idx:>2}. [iter {ch.iteration} | {ch.pass_name}] ({ch.scope}) "
                f"{ch.detail}: {body}"
            )
        return "\n".join(lines)

    def format_stats(self) -> str:
        """Format before/after instruction counts and pass totals."""
        s = self.stats
        return (
            f"Instructions: {s.before_count} -> {s.after_count} "
            f"({s.removed_count:+d}, {s.reduction_percent:.1f}% reduction) | "
            f"Basic blocks: {s.before_blocks} -> {s.after_blocks} | "
            f"Loops detected: {s.loops_detected} | "
            f"Iterations: {s.iterations}\n"
            f"Pass totals: constant_folds={s.constant_folds}, "
            f"dead_code_removed={s.dead_code_removed}, "
            f"unreachable_removed={s.unreachable_removed}, "
            f"licm_hoisted={s.licm_hoisted}"
        )

    def format_verification(self) -> str:
        """Format verification status for the optimized TAC stream."""
        return format_verification(self.verification)


# ---------------------------------------------------------------------------
# Helpers for literals, operands, globals, and liveness
# ---------------------------------------------------------------------------

def _is_int_literal(token: str) -> bool:
    return bool(_INT_LITERAL_RE.match(token))


def _is_float_literal(token: str) -> bool:
    return bool(_FLOAT_LITERAL_RE.match(token))


def _is_string_literal(token: str) -> bool:
    return len(token) >= 2 and token[0] == '"' and token[-1] == '"'


def _is_literal(token: str) -> bool:
    return _is_int_literal(token) or _is_float_literal(token) or _is_string_literal(token)


def _is_var_name(token: str) -> bool:
    return bool(token) and not _is_literal(token) and token not in ("this", "super")


def _parse_number(token: str) -> Optional[int | float]:
    if _is_int_literal(token):
        return int(token)
    if _is_float_literal(token):
        return float(token)
    return None


def _format_float(value: float) -> str:
    if value == 0.0:
        return "0.0"
    formatted = f"{value:g}"
    if "." not in formatted and "e" not in formatted and "E" not in formatted:
        return f"{formatted}.0"
    return formatted


def _is_temp(name: str) -> bool:
    return bool(_TEMP_RE.match(name))


def _collect_globals(instructions: list[TACInstruction]) -> set[str]:
    """Collect identifiers declared in the global scope (outside funcs/classes)."""
    globals_set: set[str] = set()
    in_func = False
    in_class = False
    for instr in instructions:
        if instr.op == TACOp.CLASS_BEGIN:
            in_class = True
        elif instr.op == TACOp.CLASS_END:
            in_class = False
        elif instr.op == TACOp.FUNC_BEGIN:
            in_func = True
        elif instr.op == TACOp.FUNC_END:
            in_func = False
        elif not in_func and not in_class and instr.op == TACOp.DECLARE and instr.result:
            globals_set.add(instr.result)
    return globals_set


def _instr_uses(instr: TACInstruction) -> set[str]:
    """Return variable/temp names read by a TAC instruction."""
    uses: set[str] = set()
    op = instr.op
    if op == TACOp.ASSIGN or op == TACOp.NEG:
        candidates = (instr.arg1,)
    elif op in _BINARY_ARITH_LOGIC_OPS:
        candidates = (instr.arg1, instr.arg2)
    elif op == TACOp.ARRAY_LOAD:
        candidates = (instr.arg1, instr.arg2)
    elif op == TACOp.ARRAY_STORE:
        candidates = (instr.result, instr.arg1, instr.arg2)
    elif op == TACOp.ALLOC_ARRAY:
        candidates = (instr.arg1,)
    elif op == TACOp.STACK_PUSH:
        candidates = (instr.arg1, instr.arg2)
    elif op in (TACOp.STACK_POP, TACOp.STACK_PEEK, TACOp.STACK_EMPTY):
        candidates = (instr.arg1,)
    elif op == TACOp.MEMBER_LOAD:
        candidates = (instr.arg1,)
    elif op == TACOp.MEMBER_STORE:
        candidates = (instr.result, instr.arg2)
    elif op in (TACOp.IF_FALSE, TACOp.IF_TRUE, TACOp.PARAM, TACOp.RETURN):
        candidates = (instr.arg1,)
    elif op == TACOp.CALL_METHOD:
        receiver, _, _ = instr.arg1.partition(".")
        candidates = (receiver,)
    else:
        candidates = ()

    for tok in candidates:
        if _is_var_name(tok):
            uses.add(tok)
    return uses


def _instr_def(instr: TACInstruction) -> Optional[str]:
    """Return the scalar/container variable written by this instruction, if any."""
    if instr.op in _PURE_SCALAR_OPS or instr.op in (
        TACOp.RECEIVE,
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
        if instr.result and _is_var_name(instr.result):
            return instr.result
    return None


def _eval_unary_neg(arg: str, data_type: Optional[str]) -> Optional[tuple[str, str]]:
    num = _parse_number(arg)
    if num is None:
        return None
    if isinstance(num, float) or data_type == "Float":
        return _format_float(-float(num)), "Float"
    return str(-num), "Integer"


def _eval_binary(
    op: TACOp,
    arg1: str,
    arg2: str,
    data_type: Optional[str],
) -> Optional[tuple[str, str]]:
    if op == TACOp.EQ and _is_string_literal(arg1) and _is_string_literal(arg2):
        return ("1" if arg1 == arg2 else "0"), "Boolean"

    left = _parse_number(arg1)
    right = _parse_number(arg2)
    if left is None or right is None:
        return None

    is_float = isinstance(left, float) or isinstance(right, float) or data_type == "Float"

    if op == TACOp.MUL:
        if is_float:
            return _format_float(float(left) * float(right)), "Float"
        return str(int(left) * int(right)), "Integer"
    if op == TACOp.SUB:
        if is_float:
            return _format_float(float(left) - float(right)), "Float"
        return str(int(left) - int(right)), "Integer"
    if op == TACOp.DIV:
        if float(right) == 0.0:
            return None  # Preserve potential runtime division by zero.
        if is_float:
            return _format_float(float(left) / float(right)), "Float"
        # Truncate toward zero to match C/Java integer division semantics.
        return str(int(int(left) / int(right))), "Integer"
    if op == TACOp.GT:
        return ("1" if left > right else "0"), "Boolean"
    if op == TACOp.EQ:
        return ("1" if left == right else "0"), "Boolean"
    return None


def _is_truthy_constant(token: str) -> Optional[bool]:
    if _is_int_literal(token):
        return int(token) != 0
    if _is_float_literal(token):
        return float(token) != 0.0
    return None


def _next_label_number(instructions: list[TACInstruction]) -> int:
    max_num = -1
    for instr in instructions:
        if instr.is_label_def() and instr.result:
            match = _AUTO_LABEL_RE.match(instr.result)
            if match:
                max_num = max(max_num, int(match.group(1)))
    return max_num + 1


# ---------------------------------------------------------------------------
# Pass 1: Constant Folding (with intra-block constant propagation)
# ---------------------------------------------------------------------------

def _run_constant_folding(
    instructions: list[TACInstruction],
    iteration: int,
    globals_set: set[str],
    changes: list[OptimizationChange],
) -> tuple[list[TACInstruction], int]:
    """Fold constant expressions/branches using intra-block constant propagation."""
    cfg = build_cfg(instructions)
    out: list[TACInstruction] = []
    fold_count = 0

    for block in cfg.blocks:
        const_env: dict[str, tuple[str, Optional[str]]] = {}
        # A block starting in a class header never computes runtime expressions.
        if block.scope.startswith("class:"):
            out.extend(block.instructions)
            continue

        for instr in block.instructions:
            op = instr.op
            if instr.is_label_def():
                out.append(instr)
                continue

            # Replace operand uses with known intra-block constants where safe.
            def _sub(tok: str) -> str:
                if tok in const_env:
                    return const_env[tok][0]
                return tok

            if op == TACOp.NEG:
                src = _sub(instr.arg1)
                folded = _eval_unary_neg(src, instr.data_type)
                if folded is not None:
                    val, rtype = folded
                    new_instr = TACInstruction(
                        TACOp.ASSIGN, val, "", instr.result,
                        data_type=rtype, line=instr.line, column=instr.column,
                    )
                    changes.append(OptimizationChange(
                        iteration, "constant_folding", block.scope,
                        "folded unary negation", instr.format(), new_instr.format(),
                    ))
                    out.append(new_instr)
                    if _is_var_name(instr.result):
                        const_env[instr.result] = (val, rtype)
                    fold_count += 1
                    continue
                if src != instr.arg1:
                    new_instr = TACInstruction(
                        TACOp.NEG, src, "", instr.result,
                        data_type=instr.data_type, line=instr.line, column=instr.column,
                    )
                    changes.append(OptimizationChange(
                        iteration, "constant_folding", block.scope,
                        "propagated constant operand", instr.format(), new_instr.format(),
                    ))
                    out.append(new_instr)
                    fold_count += 1
                else:
                    out.append(instr)
                const_env.pop(instr.result, None)
                continue

            if op in _BINARY_ARITH_LOGIC_OPS:
                a1, a2 = _sub(instr.arg1), _sub(instr.arg2)
                folded = _eval_binary(op, a1, a2, instr.data_type)
                if folded is not None:
                    val, rtype = folded
                    new_instr = TACInstruction(
                        TACOp.ASSIGN, val, "", instr.result,
                        data_type=rtype, line=instr.line, column=instr.column,
                    )
                    changes.append(OptimizationChange(
                        iteration, "constant_folding", block.scope,
                        f"folded '{op.value}'", instr.format(), new_instr.format(),
                    ))
                    out.append(new_instr)
                    if _is_var_name(instr.result):
                        const_env[instr.result] = (val, rtype)
                    fold_count += 1
                    continue
                if a1 != instr.arg1 or a2 != instr.arg2:
                    new_instr = TACInstruction(
                        op, a1, a2, instr.result,
                        data_type=instr.data_type, line=instr.line, column=instr.column,
                    )
                    changes.append(OptimizationChange(
                        iteration, "constant_folding", block.scope,
                        "propagated constant operand", instr.format(), new_instr.format(),
                    ))
                    out.append(new_instr)
                    fold_count += 1
                else:
                    out.append(instr)
                const_env.pop(instr.result, None)
                continue

            if op == TACOp.ASSIGN:
                src = _sub(instr.arg1)
                if _is_literal(src):
                    if src != instr.arg1:
                        new_instr = TACInstruction(
                            TACOp.ASSIGN, src, "", instr.result,
                            data_type=instr.data_type, line=instr.line, column=instr.column,
                        )
                        changes.append(OptimizationChange(
                            iteration, "constant_folding", block.scope,
                            "propagated constant assignment", instr.format(), new_instr.format(),
                        ))
                        out.append(new_instr)
                        fold_count += 1
                    else:
                        out.append(instr)
                    if _is_var_name(instr.result):
                        const_env[instr.result] = (src, instr.data_type)
                else:
                    out.append(instr)
                    if _is_var_name(instr.result):
                        const_env.pop(instr.result, None)
                continue

            if op in (TACOp.IF_FALSE, TACOp.IF_TRUE):
                cond = _sub(instr.arg1)
                truth = _is_truthy_constant(cond)
                if truth is not None:
                    take_jump = (not truth) if op == TACOp.IF_FALSE else truth
                    if take_jump:
                        new_instr = TACInstruction(
                            TACOp.GOTO, "", "", instr.result,
                            line=instr.line, column=instr.column,
                        )
                        changes.append(OptimizationChange(
                            iteration, "constant_folding", block.scope,
                            "folded constant conditional branch to goto",
                            instr.format(), new_instr.format(),
                        ))
                        out.append(new_instr)
                    else:
                        changes.append(OptimizationChange(
                            iteration, "constant_folding", block.scope,
                            "eliminated untaken constant branch",
                            instr.format(), "",
                        ))
                    fold_count += 1
                    continue
                if cond != instr.arg1:
                    new_instr = TACInstruction(
                        op, cond, "", instr.result,
                        line=instr.line, column=instr.column,
                    )
                    changes.append(OptimizationChange(
                        iteration, "constant_folding", block.scope,
                        "propagated constant condition", instr.format(), new_instr.format(),
                    ))
                    out.append(new_instr)
                    fold_count += 1
                else:
                    out.append(instr)
                continue

            # Propagate known constants into read-only positions of other ops.
            new_instr = instr
            if op == TACOp.PARAM and instr.arg1 in const_env:
                new_instr = TACInstruction(
                    op, _sub(instr.arg1), "", "",
                    data_type=instr.data_type, line=instr.line, column=instr.column,
                )
            elif op == TACOp.RETURN and instr.arg1 in const_env:
                new_instr = TACInstruction(
                    op, _sub(instr.arg1), "", "",
                    data_type=instr.data_type, line=instr.line, column=instr.column,
                )
            elif op == TACOp.ARRAY_STORE and (instr.arg1 in const_env or instr.arg2 in const_env):
                new_instr = TACInstruction(
                    op, _sub(instr.arg1), _sub(instr.arg2), instr.result,
                    data_type=instr.data_type, line=instr.line, column=instr.column,
                )
            elif op == TACOp.ARRAY_LOAD and instr.arg2 in const_env:
                new_instr = TACInstruction(
                    op, instr.arg1, _sub(instr.arg2), instr.result,
                    data_type=instr.data_type, line=instr.line, column=instr.column,
                )
            elif op == TACOp.STACK_PUSH and instr.arg2 in const_env:
                new_instr = TACInstruction(
                    op, instr.arg1, _sub(instr.arg2), "",
                    data_type=instr.data_type, line=instr.line, column=instr.column,
                )
            elif op == TACOp.MEMBER_STORE and instr.arg2 in const_env:
                new_instr = TACInstruction(
                    op, instr.arg1, _sub(instr.arg2), instr.result,
                    data_type=instr.data_type, line=instr.line, column=instr.column,
                )

            if new_instr != instr:
                changes.append(OptimizationChange(
                    iteration, "constant_folding", block.scope,
                    "propagated constant operand", instr.format(), new_instr.format(),
                ))
                fold_count += 1
            out.append(new_instr)

            # Invalidate defined variables and conservatively clear globals on calls.
            defined = _instr_def(new_instr)
            if defined:
                const_env.pop(defined, None)
            if op in (TACOp.CALL, TACOp.CALL_METHOD):
                for g in globals_set:
                    const_env.pop(g, None)

    return out, fold_count


# ---------------------------------------------------------------------------
# Pass 2: Dead Code Elimination (unreachable + liveness + unused labels)
# ---------------------------------------------------------------------------

def _eliminate_unreachable_code(
    instructions: list[TACInstruction],
    iteration: int,
    changes: list[OptimizationChange],
) -> tuple[list[TACInstruction], int]:
    """Remove instructions after unconditional jumps/returns and unreachable blocks."""
    # First remove unreachable basic blocks within each subprogram.
    cfg = build_cfg(instructions)
    reachable_blocks: set[str] = set()

    for scope, entry_id in cfg.entry_blocks.items():
        if scope.startswith("class:"):
            continue
        stack = [entry_id]
        while stack:
            bid = stack.pop()
            if bid in reachable_blocks:
                continue
            reachable_blocks.add(bid)
            for succ in cfg.get_block(bid).successors:
                if succ not in reachable_blocks:
                    stack.append(succ)

    removed = 0
    kept: list[TACInstruction] = []
    for block in cfg.blocks:
        if block.scope.startswith("class:") or block.block_id in reachable_blocks:
            kept.extend(block.instructions)
            continue
        # Preserve structural markers (FUNC_BEGIN/FUNC_END/CLASS_*).
        for instr in block.instructions:
            if instr.op in (TACOp.FUNC_BEGIN, TACOp.FUNC_END, TACOp.CLASS_BEGIN, TACOp.CLASS_END):
                kept.append(instr)
            elif instr.op == TACOp.LABEL:
                # Dropped here; only unreachable labels live in unreachable blocks.
                changes.append(OptimizationChange(
                    iteration, "dead_code_elimination", block.scope,
                    "removed unreachable label", instr.format(), "",
                ))
                removed += 1
            else:
                changes.append(OptimizationChange(
                    iteration, "dead_code_elimination", block.scope,
                    "removed unreachable instruction", instr.format(), "",
                ))
                removed += 1

    # Also drop any trailing straight-line code immediately after GOTO / RETURN.
    cleaned: list[TACInstruction] = []
    dead = False
    scope = "global"
    for instr in kept:
        if instr.op == TACOp.FUNC_BEGIN:
            scope = instr.result
            dead = False
            cleaned.append(instr)
            continue
        if instr.is_label_def():
            dead = False
            cleaned.append(instr)
            if instr.op == TACOp.FUNC_END:
                scope = "global"
            continue
        if dead:
            changes.append(OptimizationChange(
                iteration, "dead_code_elimination", scope,
                "removed unreachable code after terminator", instr.format(), "",
            ))
            removed += 1
            continue
        cleaned.append(instr)
        if instr.op in (TACOp.GOTO, TACOp.RETURN):
            dead = True

    return cleaned, removed


def _compute_liveness(
    scope_blocks: list[BasicBlock],
    globals_set: set[str],
) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """Compute backward live-in and live-out sets for a subprogram's basic blocks."""
    scope_ids = {b.block_id for b in scope_blocks}
    use_map: dict[str, set[str]] = {}
    def_map: dict[str, set[str]] = {}

    for block in scope_blocks:
        b_use: set[str] = set()
        b_def: set[str] = set()
        for instr in block.instructions:
            if instr.op in (TACOp.CALL, TACOp.CALL_METHOD):
                # Calls may read any global variable.
                b_use |= (globals_set - b_def)
            for v in _instr_uses(instr):
                if v not in b_def:
                    b_use.add(v)
            d = _instr_def(instr)
            if d:
                b_def.add(d)
        use_map[block.block_id] = b_use
        def_map[block.block_id] = b_def

    live_in: dict[str, set[str]] = {b.block_id: set() for b in scope_blocks}
    live_out: dict[str, set[str]] = {b.block_id: set() for b in scope_blocks}

    changed = True
    while changed:
        changed = False
        for block in reversed(scope_blocks):
            bid = block.block_id
            new_out: set[str] = set()
            if block.instructions and block.instructions[-1].op in (TACOp.RETURN, TACOp.FUNC_END):
                new_out |= globals_set
            for succ in block.successors:
                if succ in scope_ids:
                    new_out |= live_in[succ]
            new_in = use_map[bid] | (new_out - def_map[bid])
            if new_out != live_out[bid] or new_in != live_in[bid]:
                live_out[bid] = new_out
                live_in[bid] = new_in
                changed = True

    return live_in, live_out


def _eliminate_dead_assignments(
    instructions: list[TACInstruction],
    iteration: int,
    globals_set: set[str],
    changes: list[OptimizationChange],
) -> tuple[list[TACInstruction], int]:
    """Eliminate pure scalar assignments whose results are never read."""
    cfg = build_cfg(instructions)
    by_scope: dict[str, list[BasicBlock]] = {}
    for block in cfg.blocks:
        if not block.scope.startswith("class:"):
            by_scope.setdefault(block.scope, []).append(block)

    live_out_all: dict[str, set[str]] = {}
    for scope, scope_blocks in by_scope.items():
        if scope == "global":
            # All globals remain live after top-level initialization.
            for b in scope_blocks:
                live_out_all[b.block_id] = set(globals_set)
            continue
        _, l_out = _compute_liveness(scope_blocks, globals_set)
        live_out_all.update(l_out)

    removed = 0
    out: list[TACInstruction] = []
    for block in cfg.blocks:
        if block.scope.startswith("class:"):
            out.extend(block.instructions)
            continue

        live = set(live_out_all.get(block.block_id, set()))
        kept_rev: list[TACInstruction] = []
        for instr in reversed(block.instructions):
            op = instr.op
            if op in _PURE_SCALAR_OPS and _is_var_name(instr.result):
                res = instr.result
                # Never drop a definition of a global variable or a live variable.
                if res not in live and (block.scope == "global" or res not in globals_set):
                    if res not in globals_set:
                        changes.append(OptimizationChange(
                            iteration, "dead_code_elimination", block.scope,
                            f"removed dead assignment to '{res}'", instr.format(), "",
                        ))
                        removed += 1
                        continue
            # Update backward liveness.
            defined = _instr_def(instr)
            if defined:
                live.discard(defined)
            if op in (TACOp.CALL, TACOp.CALL_METHOD):
                live |= globals_set
            live |= _instr_uses(instr)
            kept_rev.append(instr)

        out.extend(reversed(kept_rev))

    # Remove unused local DECLARE statements (never remove globals or class fields).
    referenced_in_scope: dict[str, set[str]] = {}
    scope = "global"
    in_class = False
    for instr in out:
        if instr.op == TACOp.CLASS_BEGIN:
            in_class = True
        elif instr.op == TACOp.CLASS_END:
            in_class = False
        elif instr.op == TACOp.FUNC_BEGIN:
            scope = instr.result
            referenced_in_scope.setdefault(scope, set())
        elif instr.op == TACOp.FUNC_END:
            scope = "global"
        elif not in_class and scope != "global" and instr.op != TACOp.DECLARE:
            refs = referenced_in_scope.setdefault(scope, set())
            refs |= _instr_uses(instr)
            d = _instr_def(instr)
            if d:
                refs.add(d)

    final: list[TACInstruction] = []
    scope = "global"
    in_class = False
    for instr in out:
        if instr.op == TACOp.CLASS_BEGIN:
            in_class = True
        elif instr.op == TACOp.CLASS_END:
            in_class = False
        elif instr.op == TACOp.FUNC_BEGIN:
            scope = instr.result
        elif instr.op == TACOp.FUNC_END:
            scope = "global"
        elif (
            not in_class
            and scope != "global"
            and instr.op == TACOp.DECLARE
            and instr.result
            and instr.result not in referenced_in_scope.get(scope, set())
        ):
            changes.append(OptimizationChange(
                iteration, "dead_code_elimination", scope,
                f"removed unused local declaration '{instr.result}'", instr.format(), "",
            ))
            removed += 1
            continue
        final.append(instr)

    return final, removed


def _remove_redundant_jumps_and_labels(
    instructions: list[TACInstruction],
    iteration: int,
    changes: list[OptimizationChange],
) -> tuple[list[TACInstruction], int]:
    """Remove fallthrough gotos and unreferenced auto-generated labels (L0, L1, ...)."""
    removed = 0
    scope = "global"
    no_fallthrough: list[TACInstruction] = []
    n = len(instructions)
    for idx, instr in enumerate(instructions):
        if instr.op == TACOp.FUNC_BEGIN:
            scope = instr.result
        elif instr.op == TACOp.FUNC_END:
            scope = "global"
        if (
            instr.op == TACOp.GOTO
            and idx + 1 < n
            and instructions[idx + 1].op == TACOp.LABEL
            and instructions[idx + 1].result == instr.result
        ):
            changes.append(OptimizationChange(
                iteration, "dead_code_elimination", scope,
                "removed redundant jump to next label", instr.format(), "",
            ))
            removed += 1
            continue
        no_fallthrough.append(instr)

    used_labels = {i.result for i in no_fallthrough if i.op in JUMP_OPS}
    out: list[TACInstruction] = []
    scope = "global"
    for instr in no_fallthrough:
        if instr.op == TACOp.FUNC_BEGIN:
            scope = instr.result
        elif instr.op == TACOp.FUNC_END:
            scope = "global"
        if (
            instr.op == TACOp.LABEL
            and _AUTO_LABEL_RE.match(instr.result)
            and instr.result not in used_labels
        ):
            changes.append(OptimizationChange(
                iteration, "dead_code_elimination", scope,
                f"removed unused label '{instr.result}'", instr.format(), "",
            ))
            removed += 1
            continue
        out.append(instr)

    return out, removed


# ---------------------------------------------------------------------------
# Pass 3: Loop-Invariant Code Motion (LICM)
# ---------------------------------------------------------------------------

def _is_safe_licm_op(instr: TACInstruction) -> bool:
    """Return True if an instruction is pure and safe to hoist out of a loop."""
    if instr.op not in _PURE_SCALAR_OPS:
        return False
    if instr.op == TACOp.DIV:
        # Only hoist division when the divisor is a known non-zero numeric literal.
        num = _parse_number(instr.arg2)
        return num is not None and float(num) != 0.0
    return True


def _run_licm(
    instructions: list[TACInstruction],
    iteration: int,
    globals_set: set[str],
    changes: list[OptimizationChange],
) -> tuple[list[TACInstruction], int]:
    """Hoist loop-invariant pure instructions out of natural loops."""
    cfg = build_cfg(instructions)
    if not cfg.loops:
        return instructions, 0

    block_by_id = {b.block_id: b for b in cfg.blocks}
    hoisted_total = 0

    # Process one loop per pass step so CFG indices remain exact on every hoist.
    for loop in cfg.loops:
        hoisted = _hoist_for_loop(instructions, cfg, block_by_id, loop, iteration, globals_set, changes)
        if hoisted is not None:
            new_instrs, count = hoisted
            return new_instrs, hoisted_total + count

    return instructions, hoisted_total


def _hoist_for_loop(
    instructions: list[TACInstruction],
    cfg: ControlFlowGraph,
    block_by_id: dict[str, BasicBlock],
    loop: NaturalLoop,
    iteration: int,
    globals_set: set[str],
    changes: list[OptimizationChange],
) -> Optional[tuple[list[TACInstruction], int]]:
    body_set = set(loop.body_block_ids)
    header_block = block_by_id[loop.header_id]

    # Collect definitions and read-before-def info inside the loop.
    def_counts: dict[str, int] = {}
    def_indices: dict[str, list[int]] = {}
    loop_defs: set[str] = set()
    loop_decls: dict[str, int] = {}
    has_calls = False

    # Compute scope liveness so we don't hoist a variable that is live-in to header.
    scope_blocks = [b for b in cfg.blocks if b.scope == loop.scope]
    live_in, _ = _compute_liveness(scope_blocks, globals_set)
    header_live_in = live_in.get(loop.header_id, set())

    for bid in loop.body_block_ids:
        block = block_by_id[bid]
        for offset, instr in enumerate(block.instructions):
            abs_idx = block.start_index + offset
            if instr.op in (TACOp.CALL, TACOp.CALL_METHOD):
                has_calls = True
            if instr.op == TACOp.DECLARE and instr.result:
                loop_decls[instr.result] = abs_idx
            d = _instr_def(instr)
            if d:
                loop_defs.add(d)
                def_counts[d] = def_counts.get(d, 0) + 1
                def_indices.setdefault(d, []).append(abs_idx)

    # Identify exit blocks (loop blocks with a successor outside the loop).
    external_succs = {
        succ
        for bid in loop.body_block_ids
        for succ in block_by_id[bid].successors
        if succ not in body_set
    }
    is_do_while = loop.header_id not in {
        bid for bid in loop.body_block_ids
        if any(s not in body_set for s in block_by_id[bid].successors)
    }

    # Iteratively discover loop-invariant instructions in program order.
    invariant_set: set[int] = set()
    invariant_order: list[int] = []
    invariant_defs: set[str] = set()

    changed = True
    while changed:
        changed = False
        for bid in loop.body_block_ids:
            block = block_by_id[bid]
            for offset, instr in enumerate(block.instructions):
                abs_idx = block.start_index + offset
                if abs_idx in invariant_set or not _is_safe_licm_op(instr):
                    continue
                res = instr.result
                if not _is_var_name(res) or res in globals_set:
                    continue
                if def_counts.get(res, 0) != 1:
                    continue
                # Avoid hoisting user variables that carry a pre-loop value into the loop
                # or could be observed after a 0-iteration while/for loop.
                if not _is_temp(res):
                    if res in header_live_in:
                        continue
                    if not is_do_while and res not in loop_decls and external_succs:
                        continue
                uses = _instr_uses(instr)
                if has_calls and (uses & globals_set):
                    continue
                if all(u not in loop_defs or u in invariant_defs for u in uses):
                    invariant_set.add(abs_idx)
                    invariant_order.append(abs_idx)
                    invariant_defs.add(res)
                    changed = True

    if not invariant_order:
        return None

    # If a hoisted variable was declared inside the loop, hoist its declare right before it.
    to_hoist_indices: list[int] = []
    remove_set: set[int] = set()
    for abs_idx in invariant_order:
        instr = instructions[abs_idx]
        decl_idx = loop_decls.get(instr.result)
        if decl_idx is not None and decl_idx not in remove_set:
            to_hoist_indices.append(decl_idx)
            remove_set.add(decl_idx)
        to_hoist_indices.append(abs_idx)
        remove_set.add(abs_idx)

    hoisted_instrs = [instructions[i] for i in to_hoist_indices]
    for abs_idx in invariant_order:
        instr = instructions[abs_idx]
        changes.append(OptimizationChange(
            iteration, "licm", loop.scope,
            f"hoisted loop-invariant instruction before {loop.header_label}",
            instr.format(),
            f"moved to preheader of {loop.header_label}",
        ))

    # Determine whether we need an explicit preheader label.
    external_preds = [p for p in header_block.predecessors if p not in body_set]
    header_idx = header_block.start_index
    need_preheader_label = len(external_preds) > 1 or any(
        block_by_id[p].instructions[-1].op in JUMP_OPS
        and block_by_id[p].instructions[-1].result == loop.header_label
        for p in external_preds
    )

    preheader_label = ""
    if need_preheader_label:
        preheader_label = f"L{_next_label_number(instructions)}"

    external_pred_indices: set[int] = set()
    if need_preheader_label:
        for p in external_preds:
            pb = block_by_id[p]
            last_idx = pb.end_index - 1
            if (
                instructions[last_idx].op in JUMP_OPS
                and instructions[last_idx].result == loop.header_label
            ):
                external_pred_indices.add(last_idx)

    new_stream: list[TACInstruction] = []
    for idx, instr in enumerate(instructions):
        if idx == header_idx:
            if preheader_label:
                new_stream.append(TACInstruction(TACOp.LABEL, "", "", preheader_label, line=instr.line))
            new_stream.extend(hoisted_instrs)
        if idx in remove_set:
            continue
        if idx in external_pred_indices:
            new_stream.append(TACInstruction(
                instr.op, instr.arg1, instr.arg2, preheader_label,
                data_type=instr.data_type, line=instr.line, column=instr.column,
            ))
        else:
            new_stream.append(instr)

    return new_stream, len(invariant_order)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def optimize_tac(
    tac_program: TACProgram,
    *,
    max_iterations: int = 10,
    verify: bool = True,
) -> OptimizedTACProgram:
    """Optimize a TACProgram with constant folding, DCE, and LICM."""
    cfg_before = build_cfg(tac_program.instructions)
    current = list(tac_program.instructions)
    globals_set = _collect_globals(current)
    changes: list[OptimizationChange] = []

    constant_folds = 0
    dead_code_removed = 0
    unreachable_removed = 0
    licm_hoisted = 0
    iterations = 0

    for iteration in range(1, max_iterations + 1):
        iterations = iteration
        iter_changes = 0

        # 1. Constant folding (+ intra-block constant propagation & branch folding)
        current, c_count = _run_constant_folding(current, iteration, globals_set, changes)
        constant_folds += c_count
        iter_changes += c_count

        # 2. Dead code elimination (unreachable blocks/code + liveness + unused labels)
        current, u_count = _eliminate_unreachable_code(current, iteration, changes)
        unreachable_removed += u_count
        iter_changes += u_count

        current, d_count = _eliminate_dead_assignments(current, iteration, globals_set, changes)
        dead_code_removed += d_count
        iter_changes += d_count

        current, j_count = _remove_redundant_jumps_and_labels(current, iteration, changes)
        dead_code_removed += j_count
        iter_changes += j_count

        # 3. Loop-invariant code motion
        while True:
            current, l_count = _run_licm(current, iteration, globals_set, changes)
            if l_count == 0:
                break
            licm_hoisted += l_count
            iter_changes += l_count

        if iter_changes == 0:
            break

    optimized_tuple = tuple(current)
    cfg_after = build_cfg(optimized_tuple)
    verification = verify_tac(optimized_tuple)

    before_count = len(tac_program.instructions)
    after_count = len(optimized_tuple)
    removed_count = before_count - after_count
    reduction_percent = (removed_count / before_count * 100.0) if before_count else 0.0

    stats = OptimizationStats(
        before_count=before_count,
        after_count=after_count,
        removed_count=removed_count,
        reduction_percent=reduction_percent,
        constant_folds=constant_folds,
        dead_code_removed=dead_code_removed,
        unreachable_removed=unreachable_removed,
        licm_hoisted=licm_hoisted,
        iterations=iterations,
        before_blocks=len(cfg_before.blocks),
        after_blocks=len(cfg_after.blocks),
        loops_detected=len(cfg_before.loops),
    )

    if verify and not verification.is_valid:
        detail = "; ".join(verification.errors)
        raise RuntimeError(f"Optimized TAC failed verification: {detail}")

    return OptimizedTACProgram(
        original=tac_program,
        instructions=optimized_tuple,
        cfg_before=cfg_before,
        cfg_after=cfg_after,
        changes=tuple(changes),
        stats=stats,
        verification=verification,
    )
