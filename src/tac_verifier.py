"""Verification checks for Three-Address Code (TAC) instruction streams (Week 7)."""

from __future__ import annotations

from src.tac_ir import (
    JUMP_OPS,
    LABEL_DEF_OPS,
    JumpTargetRecord,
    TACInstruction,
    TACOp,
    TACVerificationResult,
)

_OP_CATEGORIES = (
    ({TACOp.MUL, TACOp.DIV, TACOp.SUB, TACOp.GT, TACOp.EQ, TACOp.NEG}, "arithmetic_logic"),
    ({TACOp.ASSIGN, TACOp.MEMBER_LOAD, TACOp.MEMBER_STORE}, "assignment_member"),
    (
        {
            TACOp.ALLOC_ARRAY,
            TACOp.ARRAY_LOAD,
            TACOp.ARRAY_STORE,
            TACOp.ALLOC_STACK,
            TACOp.STACK_PUSH,
            TACOp.STACK_POP,
            TACOp.STACK_PEEK,
            TACOp.STACK_EMPTY,
            TACOp.NEW_OBJ,
        },
        "container_object",
    ),
    (JUMP_OPS | LABEL_DEF_OPS, "control_flow"),
    ({TACOp.PARAM, TACOp.CALL, TACOp.CALL_METHOD, TACOp.RETURN}, "subprogram_call"),
)

_REQ_TRIPLE = frozenset({
    TACOp.MUL,
    TACOp.DIV,
    TACOp.SUB,
    TACOp.GT,
    TACOp.EQ,
    TACOp.ARRAY_LOAD,
    TACOp.ARRAY_STORE,
})
_REQ_PAIR = frozenset({
    TACOp.ASSIGN,
    TACOp.NEG,
    TACOp.ALLOC_ARRAY,
    TACOp.STACK_POP,
    TACOp.STACK_PEEK,
    TACOp.STACK_EMPTY,
})


def _categorize_op(op: TACOp) -> str:
    for ops, cat in _OP_CATEGORIES:
        if op in ops:
            return cat
    return "declaration_structure"


def verify_tac(instructions: tuple[TACInstruction, ...] | list[TACInstruction]) -> TACVerificationResult:
    """Verify jump targets, label uniqueness, operand arity, and call param matching."""
    errors: list[str] = []
    warnings: list[str] = []
    defined_labels: dict[str, int] = {}
    label_scopes: dict[str, str] = {}
    counts = {cat: 0 for _, cat in _OP_CATEGORIES}
    counts["declaration_structure"] = 0

    scope = "global"
    for idx, instr in enumerate(instructions):
        counts[_categorize_op(instr.op)] += 1
        if instr.op == TACOp.FUNC_BEGIN:
            scope = instr.result
        if instr.op in LABEL_DEF_OPS:
            if not instr.result:
                errors.append(f"Instruction {idx}: empty label definition.")
            elif instr.result in defined_labels:
                errors.append(
                    f"Instruction {idx}: duplicate label '{instr.result}' "
                    f"(first defined at {defined_labels[instr.result]})."
                )
            else:
                defined_labels[instr.result] = idx
                label_scopes[instr.result] = scope
        if instr.op == TACOp.FUNC_END:
            scope = "global"

    jump_records: list[JumpTargetRecord] = []
    pending_params, scope, dead_after = 0, "global", False

    for idx, instr in enumerate(instructions):
        op = instr.op
        if op == TACOp.FUNC_BEGIN:
            scope, pending_params, dead_after = instr.result, 0, False
            continue
        if instr.is_label_def():
            dead_after = False
            if op == TACOp.FUNC_END:
                if pending_params > 0:
                    errors.append(
                        f"Instruction {idx}: {pending_params} unconsumed param(s) before '{instr.result}'."
                    )
                    pending_params = 0
                scope = "global"
            continue

        if dead_after:
            warnings.append(f"Instruction {idx} ('{instr.format()}'): unreachable code after jump/return.")
            dead_after = False

        if op in _REQ_TRIPLE and (not instr.arg1 or not instr.arg2 or not instr.result):
            errors.append(f"Instruction {idx}: op '{op.value}' requires arg1, arg2, and result.")
        elif op in _REQ_PAIR and (not instr.arg1 or not instr.result):
            errors.append(f"Instruction {idx}: op '{op.value}' requires arg1 and result.")
        elif op == TACOp.STACK_PUSH and (not instr.arg1 or not instr.arg2):
            errors.append(f"Instruction {idx}: stack_push requires stack and value.")

        if op == TACOp.PARAM:
            if not instr.arg1:
                errors.append(f"Instruction {idx}: param requires an operand.")
            pending_params += 1
        elif op in (TACOp.CALL, TACOp.CALL_METHOD, TACOp.NEW_OBJ):
            try:
                argc = int(instr.arg2)
            except ValueError:
                errors.append(f"Instruction {idx}: invalid argument count '{instr.arg2}' in {op.value}.")
                argc = -1
            if argc >= 0:
                if pending_params < argc:
                    errors.append(
                        f"Instruction {idx}: {op.value} '{instr.arg1}' expects {argc} param(s), found {pending_params}."
                    )
                    pending_params = 0
                else:
                    pending_params -= argc

        if op in JUMP_OPS:
            target = instr.result
            target_idx = defined_labels.get(target, -1)
            ok = target_idx >= 0 and label_scopes.get(target) == scope
            if target_idx < 0:
                errors.append(f"Instruction {idx}: jump to undefined label '{target}'.")
            elif label_scopes.get(target) != scope:
                errors.append(
                    f"Instruction {idx}: jump to label '{target}' crosses subprogram boundary "
                    f"('{scope}' -> '{label_scopes.get(target)}')."
                )
            if op != TACOp.GOTO and not instr.arg1:
                errors.append(f"Instruction {idx}: conditional jump '{op.value}' missing condition operand.")
                ok = False
            jump_records.append(JumpTargetRecord(idx, op.value, instr.arg1, target, target_idx, scope, ok))
            dead_after = op == TACOp.GOTO
        elif op == TACOp.RETURN:
            dead_after = True

    if pending_params > 0:
        errors.append(f"End of TAC stream: {pending_params} unconsumed param(s) remaining.")

    return TACVerificationResult(
        is_valid=not errors,
        errors=tuple(errors),
        warnings=tuple(warnings),
        defined_labels=defined_labels,
        jump_targets=tuple(jump_records),
        instruction_counts=counts,
    )
