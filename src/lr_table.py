"""SLR(1) table construction with yacc-style conflict detection/resolution."""
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Set


@dataclass
class Conflict:
    state: int
    symbol: str
    kind: str                 # 'shift/reduce' | 'reduce/reduce'
    options: List[str]
    resolution: str
    chosen: str
    items: List[str] = field(default_factory=list)


class LRTable:
    def __init__(self, grammar, use_precedence: bool = True):
        self.g = grammar
        self.use_precedence = use_precedence
        self.conflicts: List[Conflict] = []
        self._first_follow()
        self._build_states()
        self._build_tables()

    # ---------- FIRST / FOLLOW ----------
    def _first_follow(self):
        g = self.g
        self.nullable: Set[str] = set()
        self.first: Dict[str, Set[str]] = defaultdict(set)
        changed = True
        while changed:
            changed = False
            for p in g.productions:
                if all(s in self.nullable for s in p.rhs) and p.lhs not in self.nullable:
                    self.nullable.add(p.lhs); changed = True
                for s in p.rhs:
                    add = {s} if s in g.terminals else self.first[s]
                    if not add <= self.first[p.lhs]:
                        self.first[p.lhs] |= add; changed = True
                    if s not in self.nullable:
                        break
        self.follow: Dict[str, Set[str]] = defaultdict(set)
        self.follow[g.productions[0].lhs].add("$")
        changed = True
        while changed:
            changed = False
            for p in g.productions:
                for i, B in enumerate(p.rhs):
                    if B not in g.nonterminals:
                        continue
                    add, all_null = set(), True
                    for s in p.rhs[i + 1:]:
                        add |= {s} if s in g.terminals else self.first[s]
                        if s not in self.nullable:
                            all_null = False; break
                    if all_null:
                        add |= self.follow[p.lhs]
                    if not add <= self.follow[B]:
                        self.follow[B] |= add; changed = True

    # ---------- LR(0) item sets ----------
    def _closure(self, items):
        g, result, work = self.g, set(items), list(items)
        while work:
            pi, dot = work.pop()
            rhs = g.productions[pi].rhs
            if dot < len(rhs) and rhs[dot] in g.nonterminals:
                for q in g.productions:
                    if q.lhs == rhs[dot] and (q.index, 0) not in result:
                        result.add((q.index, 0)); work.append((q.index, 0))
        return frozenset(result)

    def _goto(self, state, sym):
        moved = {(pi, d + 1) for pi, d in state
                 if d < len(self.g.productions[pi].rhs) and self.g.productions[pi].rhs[d] == sym}
        return self._closure(moved) if moved else None

    def _build_states(self):
        start = self._closure({(0, 0)})
        self.states = [start]
        self.trans: Dict[int, Dict[str, int]] = defaultdict(dict)
        index = {start: 0}
        i = 0
        while i < len(self.states):
            st = self.states[i]
            syms = {self.g.productions[pi].rhs[d] for pi, d in st
                    if d < len(self.g.productions[pi].rhs)}
            for s in sorted(syms):
                nxt = self._goto(st, s)
                if nxt not in index:
                    index[nxt] = len(self.states); self.states.append(nxt)
                self.trans[i][s] = index[nxt]
            i += 1

    def item_str(self, item):
        pi, dot = item
        p = self.g.productions[pi]
        rhs = list(p.rhs); rhs.insert(dot, "•")
        return f"{p.lhs} -> {' '.join(rhs)}"

    # ---------- ACTION / GOTO ----------
    def _build_tables(self):
        g = self.g
        self.action: Dict[int, Dict[str, tuple]] = defaultdict(dict)
        self.goto: Dict[int, Dict[str, int]] = defaultdict(dict)
        for i, st in enumerate(self.states):
            for s, j in self.trans[i].items():
                if s in g.terminals:
                    self._place(i, s, ("s", j))
                else:
                    self.goto[i][s] = j
            for pi, dot in sorted(st):
                p = g.productions[pi]
                if dot == len(p.rhs):
                    if pi == 0:
                        self._place(i, "$", ("acc",))
                    else:
                        for t in sorted(self.follow[p.lhs]):
                            self._place(i, t, ("r", pi))

    def _desc(self, a):
        if a[0] == "s":
            return f"shift {a[1]}"
        if a[0] == "r":
            return f"reduce [{self.g.productions[a[1]]}]"
        return a[0]

    def _place(self, state, t, new):
        cur = self.action[state].get(t)
        if cur is None or cur == new:
            self.action[state][t] = new
            return
        g = self.g
        items = [self.item_str(it) for it in sorted(self.states[state])]
        if "s" in (cur[0], new[0]):
            sh, rd = (cur, new) if cur[0] == "s" else (new, cur)
            p = g.productions[rd[1]]
            chosen, why = sh, "default: prefer shift (no precedence rule applies)"
            pp, tp = g.prod_prec(p), g.prec.get(t)
            if self.use_precedence and pp and tp:
                if pp[0] > tp[0]:
                    chosen, why = rd, f"rule binds tighter than '{t}' -> reduce"
                elif pp[0] < tp[0]:
                    chosen, why = sh, f"'{t}' binds tighter than the rule -> shift"
                elif tp[1] == "left":
                    chosen, why = rd, f"same precedence, '{t}' is left-associative -> reduce"
                elif tp[1] == "right":
                    chosen, why = sh, f"same precedence, '{t}' is right-associative -> shift"
                else:
                    chosen, why = ("err", f"'{t}' is non-associative"), \
                        f"same precedence, '{t}' is non-associative -> syntax error"
            kind = "shift/reduce"
        else:
            chosen = min(cur, new, key=lambda a: a[1])
            why, kind = "default: reduce by the earlier production in the grammar", "reduce/reduce"
        self.conflicts.append(Conflict(state, t, kind, [self._desc(cur), self._desc(new)],
                                       why, self._desc(chosen) if chosen[0] != "err" else "error", items))
        self.action[state][t] = chosen

    # ---------- pretty printers ----------
    def dump_states(self) -> str:
        out = []
        for i, st in enumerate(self.states):
            out.append(f"State {i}:")
            out += ["    " + self.item_str(it) for it in sorted(st)]
            for s, j in sorted(self.trans[i].items()):
                out.append(f"      {s} -> state {j}")
        return "\n".join(out)

    def conflict_report(self, limit=None) -> str:
        if not self.conflicts:
            return "No conflicts."
        lines = [f"{len(self.conflicts)} conflict(s) "
                 f"({'with' if self.use_precedence else 'WITHOUT'} precedence rules):", ""]
        for c in self.conflicts[:limit]:
            lines.append(f"[state {c.state}] {c.kind} on '{c.symbol}'")
            lines.append(f"    options   : {c.options[0]}  vs  {c.options[1]}")
            lines.append(f"    resolution: {c.resolution}")
            lines.append(f"    chosen    : {c.chosen}")
        if limit and len(self.conflicts) > limit:
            lines.append(f"... {len(self.conflicts) - limit} more")
        return "\n".join(lines)
