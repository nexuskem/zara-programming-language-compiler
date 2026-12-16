"""Lexer for the Zara language (shared with the top-down week)."""
import re
from dataclasses import dataclass
from typing import List

KEYWORDS = {"let", "print", "if", "else", "while"}

_TOKEN_RE = re.compile(
    r"""
    (?P<ws>[ \t\r]+) | (?P<nl>\n) | (?P<comment>//[^\n]*)
  | (?P<num>\d+(?:\.\d+)?)
  | (?P<id>[A-Za-z_]\w*)
  | (?P<op>==|!=|<=|>=|&&|\|\||[-+*/%<>=!(){};])
    """,
    re.VERBOSE,
)


class LexError(Exception):
    def __init__(self, msg, line, col):
        super().__init__(f"Lexical error at {line}:{col}: {msg}")
        self.line, self.col = line, col


@dataclass
class Token:
    type: str   # grammar terminal: 'num', 'id', keyword text, operator text, or '$'
    text: str
    line: int
    col: int


def tokenize(source: str) -> List[Token]:
    tokens, pos, line, line_start = [], 0, 1, 0
    while pos < len(source):
        m = _TOKEN_RE.match(source, pos)
        if not m:
            raise LexError(f"unexpected character {source[pos]!r}", line, pos - line_start + 1)
        kind, text = m.lastgroup, m.group()
        col = pos - line_start + 1
        if kind == "nl":
            line += 1
            line_start = m.end()
        elif kind in ("ws", "comment"):
            pass
        elif kind == "id":
            tokens.append(Token(text if text in KEYWORDS else "id", text, line, col))
        elif kind == "num":
            tokens.append(Token("num", text, line, col))
        else:
            tokens.append(Token(text, text, line, col))
        pos = m.end()
    tokens.append(Token("$", "$", line, pos - line_start + 1))
    return tokens
