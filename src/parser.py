"""Shift-reduce (LR) driver. Records every step so the parse can be demonstrated."""
from dataclasses import dataclass
from typing import List
from lexer import tokenize, Token
from grammar import zara_grammar
from lr_table import LRTable


class ParseError(Exception):
    def __init__(self, tok: Token, expected: List[str]):
        found = "end of input" if tok.type == "$" else repr(tok.text)
        super().__init__(f"Syntax error at {tok.line}:{tok.col}: unexpected {found}; "
                         f"expected one of: {', '.join(expected) or '(nothing)'}")
        self.token, self.expected = tok, expected


@dataclass
class Step:
    n: int
    stack: str
    lookahead: str
    action: str


class Parser:
    def __init__(self, use_precedence: bool = True):
        self.grammar = zara_grammar()
        self.table = LRTable(self.grammar, use_precedence)
        self.steps: List[Step] = []

    def parse(self, source: str):
        tokens = tokenize(source)
        g, T = self.grammar, self.table
        states, symbols, values = [0], [], []
        i, self.steps = 0, []
        while True:
            tok = tokens[i]
            act = T.action[states[-1]].get(tok.type)
            if act is None or act[0] == "err":
                expected = sorted(t for t, a in T.action[states[-1]].items() if a[0] != "err")
                raise ParseError(tok, expected)
            rest = " ".join(t.type for t in tokens[i:i + 6]) + (" …" if len(tokens) - i > 6 else "")
            if act[0] == "s":
                self._log(symbols, rest, f"shift {tok.type!r} -> state {act[1]}")
                states.append(act[1]); symbols.append(tok.type); values.append(tok.text)
                i += 1
            elif act[0] == "r":
                p = g.productions[act[1]]
                self._log(symbols, rest, f"reduce {p}")
                n = len(p.rhs)
                args = values[len(values) - n:] if n else []
                if n:
                    del states[-n:], symbols[-n:], values[-n:]
                states.append(T.goto[states[-1]][p.lhs])
                symbols.append(p.lhs); values.append(p.action(args))
            else:
                self._log(symbols, rest, "accept")
                return values[-1]

    def _log(self, symbols, rest, action):
        self.steps.append(Step(len(self.steps) + 1, " ".join(symbols) or "(empty)", rest, action))

    def trace(self) -> str:
        w = max([len(s.stack) for s in self.steps] + [5]) + 2
        lines = [f"{'Step':<5}{'Stack':<{w}}{'Input':<34}Action", "-" * (w + 70)]
        for s in self.steps:
            lines.append(f"{s.n:<5}{s.stack:<{w}}{s.lookahead:<34}{s.action}")
        return "\n".join(lines)


def parse(source: str, use_precedence: bool = True):
    return Parser(use_precedence).parse(source)
