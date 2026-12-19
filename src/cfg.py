"""Basic block partitioning, CFG construction, and natural loop detection (Week 8)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from src.tac_ir import JUMP_OPS, TACInstruction, TACOp


@dataclass(frozen=True)
class BasicBlock:
    """Maximal straight-line sequence of TAC instructions with one entry and exit."""

    block_id: str
    scope: str
    label: Optional[str]
    start_index: int
    end_index: int
    instructions: tuple[TACInstruction, ...]
    predecessors: tuple[str, ...]
    successors: tuple[str, ...]


@dataclass(frozen=True)
class NaturalLoop:
    """Natural loop identified by a back edge (latch -> header) in the CFG."""

    loop_id: str
    scope: str
    header_id: str
    latch_id: str
    header_label: str
    body_block_ids: tuple[str, ...]


@dataclass(frozen=True)
class ControlFlowGraph:
    """Basic-block control flow graph for a complete TAC instruction stream."""

    blocks: tuple[BasicBlock, ...]
    entry_blocks: dict[str, str]
    label_to_block: dict[str, str]
    loops: tuple[NaturalLoop, ...]

    def get_block(self, block_id: str) -> BasicBlock:
        """Return the basic block with the given identifier."""
        for block in self.blocks:
            if block.block_id == block_id:
                return block
        raise KeyError(f"Unknown basic block '{block_id}'.")

    def format_blocks(self) -> str:
        """Format basic blocks, CFG edges, and detected natural loops."""
        if not self.blocks:
            return "(no basic blocks)"
        lines: list[str] = []
        for block in self.blocks:
            lbl = f" label={block.label}" if block.label else ""
            preds = ", ".join(block.predecessors) if block.predecessors else "none"
            succs = ", ".join(block.successors) if block.successors else "none"
            lines.append(
                f"{block.block_id} [scope={block.scope}{lbl}, "
                f"idx={block.start_index}..{block.end_index - 1}] "
                f"(preds: {preds} | succs: {succs})"
            )
            for instr in block.instructions:
                prefix = "  " if instr.is_label_def() else "    "
                lines.append(f"{prefix}{instr.format()}")
        if self.loops:
            lines.append("\nDetected Natural Loops:")
            for loop in self.loops:
                body = ", ".join(loop.body_block_ids)
                lines.append(
                    f"  {loop.loop_id} [{loop.scope}]: header={loop.header_id} "
                    f"({loop.header_label}), latch={loop.latch_id}, blocks=[{body}]"
                )
        return "\n".join(lines)


def _compute_scopes(instructions: tuple[TACInstruction, ...]) -> list[str]:
    """Assign each instruction to 'global', a class header scope, or a subprogram."""
    scopes: list[str] = []
    current_scope = "global"
    current_class = ""
    for instr in instructions:
        if instr.op == TACOp.CLASS_BEGIN:
            current_class = instr.result
            current_scope = f"class:{current_class}"
            scopes.append(current_scope)
        elif instr.op == TACOp.CLASS_END:
            scopes.append(f"class:{instr.result}")
            current_class = ""
            current_scope = "global"
        elif instr.op == TACOp.FUNC_BEGIN:
            current_scope = instr.result
            scopes.append(current_scope)
        elif instr.op == TACOp.FUNC_END:
            scopes.append(current_scope)
            current_scope = f"class:{current_class}" if current_class else "global"
        else:
            scopes.append(current_scope)
    return scopes


def _find_leaders(
    instructions: tuple[TACInstruction, ...],
    scopes: list[str],
) -> list[int]:
    """Identify basic block leader indices using standard Dragon Book rules."""
    n = len(instructions)
    if n == 0:
        return []

    leaders: set[int] = {0}
    label_index: dict[str, int] = {}
    for idx, instr in enumerate(instructions):
        if instr.is_label_def():
            if instr.result:
                label_index[instr.result] = idx
            leaders.add(idx)

    for idx, instr in enumerate(instructions):
        if idx > 0 and scopes[idx] != scopes[idx - 1]:
            leaders.add(idx)
        if instr.op in JUMP_OPS:
            target = label_index.get(instr.result)
            if target is not None:
                leaders.add(target)
            if idx + 1 < n:
                leaders.add(idx + 1)
        elif instr.op in (TACOp.RETURN, TACOp.FUNC_END, TACOp.CLASS_END):
            if idx + 1 < n:
                leaders.add(idx + 1)

    return sorted(leaders)


def _compute_dominators(
    scope_block_ids: list[str],
    entry_id: str,
    preds_map: dict[str, list[str]],
) -> dict[str, set[str]]:
    """Compute dominator sets for every block in a single subprogram/scope."""
    all_ids = set(scope_block_ids)
    dom: dict[str, set[str]] = {
        bid: ({entry_id} if bid == entry_id else set(all_ids))
        for bid in scope_block_ids
    }
    scope_set = set(scope_block_ids)
    changed = True
    while changed:
        changed = False
        for bid in scope_block_ids:
            if bid == entry_id:
                continue
            valid_preds = [p for p in preds_map[bid] if p in scope_set]
            if not valid_preds:
                new_dom = {bid}
            else:
                inter = set(dom[valid_preds[0]])
                for p in valid_preds[1:]:
                    inter &= dom[p]
                new_dom = inter | {bid}
            if new_dom != dom[bid]:
                dom[bid] = new_dom
                changed = True
    return dom


def _detect_natural_loops(
    blocks: list[BasicBlock],
    entry_blocks: dict[str, str],
) -> tuple[NaturalLoop, ...]:
    """Find natural loops from CFG back edges using dominator sets."""
    block_by_id = {b.block_id: b for b in blocks}
    order_index = {b.block_id: idx for idx, b in enumerate(blocks)}
    preds_map = {b.block_id: list(b.predecessors) for b in blocks}

    by_scope: dict[str, list[str]] = {}
    for b in blocks:
        if not b.scope.startswith("class:"):
            by_scope.setdefault(b.scope, []).append(b.block_id)

    raw_loops: list[tuple[str, str, str, str, tuple[str, ...]]] = []
    for scope, scope_ids in by_scope.items():
        entry_id = entry_blocks.get(scope)
        if entry_id is None:
            continue
        dom = _compute_dominators(scope_ids, entry_id, preds_map)
        for bid in scope_ids:
            block = block_by_id[bid]
            for succ_id in block.successors:
                if succ_id in dom[bid]:
                    header = block_by_id[succ_id]
                    if not header.label:
                        continue
                    # Natural loop body via reverse DFS from latch stopping at header.
                    loop_nodes: set[str] = {succ_id}
                    if bid != succ_id:
                        worklist = [bid]
                        while worklist:
                            curr = worklist.pop()
                            if curr in loop_nodes:
                                continue
                            loop_nodes.add(curr)
                            for pred_id in preds_map[curr]:
                                if pred_id not in loop_nodes and pred_id in scope_ids:
                                    worklist.append(pred_id)
                    body_sorted = tuple(sorted(loop_nodes, key=lambda x: order_index[x]))
                    raw_loops.append((scope, succ_id, bid, header.label, body_sorted))

    # Deduplicate loops sharing the same (header, body) and order innermost first.
    seen: set[tuple[str, tuple[str, ...]]] = set()
    unique_loops: list[tuple[str, str, str, str, tuple[str, ...]]] = []
    for item in raw_loops:
        key = (item[1], item[4])
        if key in seen:
            continue
        seen.add(key)
        unique_loops.append(item)

    unique_loops.sort(key=lambda item: (len(item[4]), order_index[item[1]]))
    return tuple(
        NaturalLoop(
            loop_id=f"loop_{idx}",
            scope=scope,
            header_id=header_id,
            latch_id=latch_id,
            header_label=header_label,
            body_block_ids=body_ids,
        )
        for idx, (scope, header_id, latch_id, header_label, body_ids) in enumerate(unique_loops)
    )


def build_cfg(
    instructions: tuple[TACInstruction, ...] | list[TACInstruction],
) -> ControlFlowGraph:
    """Partition a TAC instruction stream into basic blocks and build its CFG."""
    inst_tuple = tuple(instructions)
    if not inst_tuple:
        return ControlFlowGraph(blocks=(), entry_blocks={}, label_to_block={}, loops=())

    scopes = _compute_scopes(inst_tuple)
    leaders = _find_leaders(inst_tuple, scopes)

    raw_blocks: list[tuple[str, str, Optional[str], int, int, tuple[TACInstruction, ...]]] = []
    label_to_block: dict[str, str] = {}
    entry_blocks: dict[str, str] = {}

    for idx, start in enumerate(leaders):
        end = leaders[idx + 1] if idx + 1 < len(leaders) else len(inst_tuple)
        bid = f"B{idx}"
        scope = scopes[start]
        slice_instrs = inst_tuple[start:end]
        first = slice_instrs[0]
        label = first.result if first.is_label_def() and first.result else None
        if label:
            label_to_block[label] = bid
        if scope not in entry_blocks and not scope.startswith("class:"):
            entry_blocks[scope] = bid
        raw_blocks.append((bid, scope, label, start, end, slice_instrs))

    succs_map: dict[str, list[str]] = {b[0]: [] for b in raw_blocks}
    preds_map: dict[str, list[str]] = {b[0]: [] for b in raw_blocks}

    def _add_edge(src: str, dst: str) -> None:
        if dst not in succs_map[src]:
            succs_map[src].append(dst)
        if src not in preds_map[dst]:
            preds_map[dst].append(src)

    for idx, (bid, scope, _label, _start, _end, slice_instrs) in enumerate(raw_blocks):
        last = slice_instrs[-1]
        if scope.startswith("class:"):
            continue
        if last.op == TACOp.GOTO:
            target_bid = label_to_block.get(last.result)
            if target_bid is not None:
                _add_edge(bid, target_bid)
        elif last.op in (TACOp.IF_FALSE, TACOp.IF_TRUE):
            target_bid = label_to_block.get(last.result)
            if target_bid is not None:
                _add_edge(bid, target_bid)
            if idx + 1 < len(raw_blocks) and raw_blocks[idx + 1][1] == scope:
                _add_edge(bid, raw_blocks[idx + 1][0])
        elif last.op in (TACOp.RETURN, TACOp.FUNC_END):
            continue
        else:
            if idx + 1 < len(raw_blocks) and raw_blocks[idx + 1][1] == scope:
                _add_edge(bid, raw_blocks[idx + 1][0])

    blocks = [
        BasicBlock(
            block_id=bid,
            scope=scope,
            label=label,
            start_index=start,
            end_index=end,
            instructions=slice_instrs,
            predecessors=tuple(preds_map[bid]),
            successors=tuple(succs_map[bid]),
        )
        for bid, scope, label, start, end, slice_instrs in raw_blocks
    ]

    loops = _detect_natural_loops(blocks, entry_blocks)
    return ControlFlowGraph(
        blocks=tuple(blocks),
        entry_blocks=entry_blocks,
        label_to_block=label_to_block,
        loops=loops,
    )
