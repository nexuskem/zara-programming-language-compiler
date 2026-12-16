"""Zara grammar + operator precedence.

The expression and if/else rules are deliberately AMBIGUOUS
(Expr -> Expr + Expr, 'if' without mandatory braces). The LR table builder
finds the resulting conflicts and resolves them with the precedence table
below, exactly like yacc/bison's %left / %right / %nonassoc / %prec.
"""
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple
from ast_nodes import Node


@dataclass
class Production:
    index: int
    lhs: str
    rhs: Tuple[str, ...]
    action: Callable
    prec: Optional[str] = None   # explicit %prec symbol

    def __str__(self):
        return f"{self.lhs} -> {' '.join(self.rhs) if self.rhs else 'ε'}"


# lowest precedence first; later rows bind tighter
PRECEDENCE: List[Tuple[str, List[str]]] = [
    ("nonassoc", ["IFX"]),            # 'if (c) S'      (lower than else -> shift)
    ("nonassoc", ["else"]),           # dangling else binds to nearest if
    ("left",     ["||"]),
    ("left",     ["&&"]),
    ("nonassoc", ["==", "!="]),
    ("nonassoc", ["<", ">", "<=", ">="]),
    ("left",     ["+", "-"]),
    ("left",     ["*", "/", "%"]),
    ("right",    ["UMINUS"]),         # unary - and !
]

BINOPS = ["||", "&&", "==", "!=", "<", ">", "<=", ">=", "+", "-", "*", "/", "%"]


class Grammar:
    def __init__(self, rules, precedence, start):
        self.start = start
        self.productions: List[Production] = [
            Production(0, start + "'", (start,), lambda v: v[0])
        ]
        for lhs, rhs, action, *prec in rules:
            self.productions.append(
                Production(len(self.productions), lhs, tuple(rhs.split()), action,
                           prec[0] if prec else None))
        self.nonterminals = {p.lhs for p in self.productions}
        self.terminals = {s for p in self.productions for s in p.rhs
                          if s not in self.nonterminals} | {"$"}
        self.prec: Dict[str, Tuple[int, str]] = {}
        for level, (assoc, syms) in enumerate(precedence):
            for s in syms:
                self.prec[s] = (level, assoc)

    def prod_prec(self, p: Production):
        if p.prec:
            return self.prec.get(p.prec)
        for s in reversed(p.rhs):          # default: precedence of last terminal
            if s in self.terminals:
                return self.prec.get(s)
        return None


def zara_grammar() -> Grammar:
    N = Node
    rules = [
        ("Program", "Stmts",              lambda v: N("Program", v[0])),
        ("Stmts",   "Stmts Stmt",         lambda v: v[0] + [v[1]]),
        ("Stmts",   "",                   lambda v: []),
        ("Stmt",    "let id = Expr ;",    lambda v: N("Let", [v[3]], v[1])),
        ("Stmt",    "id = Expr ;",        lambda v: N("Assign", [v[2]], v[0])),
        ("Stmt",    "print Expr ;",       lambda v: N("Print", [v[1]])),
        ("Stmt",    "if ( Expr ) Stmt",   lambda v: N("If", [v[2], v[4]]), "IFX"),
        ("Stmt",    "if ( Expr ) Stmt else Stmt",
                                          lambda v: N("If", [v[2], v[4], v[6]])),
        ("Stmt",    "while ( Expr ) Stmt", lambda v: N("While", [v[2], v[4]])),
        ("Stmt",    "{ Stmts }",          lambda v: N("Block", v[1])),
    ]
    for op in BINOPS:
        rules.append(("Expr", f"Expr {op} Expr",
                      (lambda o: lambda v: N("BinOp", [v[0], v[2]], o))(op)))
    rules += [
        ("Expr", "- Expr", lambda v: N("Unary", [v[1]], "-"), "UMINUS"),
        ("Expr", "! Expr", lambda v: N("Unary", [v[1]], "!"), "UMINUS"),
        ("Expr", "( Expr )", lambda v: v[1]),
        ("Expr", "num",      lambda v: N("Num", value=v[0])),
        ("Expr", "id",       lambda v: N("Id", value=v[0])),
    ]
    return Grammar(rules, PRECEDENCE, "Program")
