"""Regex-based lexical analyzer for the Zara programming language."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import re
from typing import Any, Optional


class TokenType(str, Enum):
    # Data type keywords
    INTEGER = "INTEGER"
    FLOAT = "FLOAT"
    STRING = "STRING"
    ARRAY = "ARRAY"
    STACK = "STACK"
    VOID = "VOID"

    # Control flow keywords
    IF = "IF"
    ELSE = "ELSE"
    DO = "DO"
    WHILE = "WHILE"
    FOR = "FOR"

    # Subprogram and OOP keywords
    FUNCTION = "FUNCTION"
    METHOD = "METHOD"
    CLASS = "CLASS"
    EXTENDS = "EXTENDS"
    NEW = "NEW"
    RETURN = "RETURN"
    THIS = "THIS"
    SUPER = "SUPER"

    # Identifiers and literals
    IDENTIFIER = "IDENTIFIER"
    INT_LITERAL = "INT_LITERAL"
    FLOAT_LITERAL = "FLOAT_LITERAL"
    STRING_LITERAL = "STRING_LITERAL"

    # Operators
    EQ = "EQ"
    ASSIGN = "ASSIGN"
    MUL = "MUL"
    DIV = "DIV"
    MINUS = "MINUS"
    GT = "GT"

    # Punctuation / delimiters
    LT = "LT"
    SEMICOLON = "SEMICOLON"
    COMMA = "COMMA"
    COLON = "COLON"
    DOT = "DOT"
    LPAREN = "LPAREN"
    RPAREN = "RPAREN"
    LBRACE = "LBRACE"
    RBRACE = "RBRACE"
    LBRACKET = "LBRACKET"
    RBRACKET = "RBRACKET"

    EOF = "EOF"


KEYWORDS: dict[str, TokenType] = {
    "Integer": TokenType.INTEGER,
    "Float": TokenType.FLOAT,
    "String": TokenType.STRING,
    "Array": TokenType.ARRAY,
    "Stack": TokenType.STACK,
    "Void": TokenType.VOID,
    "if": TokenType.IF,
    "else": TokenType.ELSE,
    "do": TokenType.DO,
    "while": TokenType.WHILE,
    "for": TokenType.FOR,
    "function": TokenType.FUNCTION,
    "method": TokenType.METHOD,
    "class": TokenType.CLASS,
    "extends": TokenType.EXTENDS,
    "new": TokenType.NEW,
    "return": TokenType.RETURN,
    "this": TokenType.THIS,
    "super": TokenType.SUPER,
}

_SIMPLE_TOKENS: dict[str, TokenType] = {
    "EQ": TokenType.EQ,
    "ASSIGN": TokenType.ASSIGN,
    "MUL": TokenType.MUL,
    "DIV": TokenType.DIV,
    "MINUS": TokenType.MINUS,
    "GT": TokenType.GT,
    "LT": TokenType.LT,
    "SEMICOLON": TokenType.SEMICOLON,
    "COMMA": TokenType.COMMA,
    "COLON": TokenType.COLON,
    "DOT": TokenType.DOT,
    "LPAREN": TokenType.LPAREN,
    "RPAREN": TokenType.RPAREN,
    "LBRACE": TokenType.LBRACE,
    "RBRACE": TokenType.RBRACE,
    "LBRACKET": TokenType.LBRACKET,
    "RBRACKET": TokenType.RBRACKET,
}

# Ordered longest-match-first so comments beat '/', '==' beats '=', and floats beat ints.
_TOKEN_SPEC: tuple[tuple[str, str], ...] = (
    ("LINE_COMMENT", r"//[^\r\n]*"),
    ("BLOCK_COMMENT", r"/\*[\s\S]*?\*/"),
    ("UNCLOSED_BLOCK_COMMENT", r"/\*[\s\S]*"),
    ("NEWLINE", r"\r\n|\n|\r"),
    ("WHITESPACE", r"[ \t\f\v]+"),
    ("STRING_LITERAL", r'"(?:\\[^\r\n]|[^"\\\r\n])*"'),
    ("UNCLOSED_STRING", r'"(?:\\[^\r\n]|[^"\\\r\n])*\\?'),
    (
        "MALFORMED_NUMBER",
        "|".join(
            (
                r"[0-9]+(?:\.[0-9]*){2,}[A-Za-z0-9_]*",
                r"[0-9]+\.[A-Za-z_][A-Za-z0-9_]*",
                r"[0-9]+\.(?![0-9])",
                r"\.[0-9]+(?:\.[0-9]*)*[A-Za-z0-9_]*",
                r"[0-9]+(?:\.[0-9]+)?[A-Za-z_][A-Za-z0-9_]*",
            )
        ),
    ),
    ("FLOAT_LITERAL", r"[0-9]+\.[0-9]+"),
    ("INT_LITERAL", r"[0-9]+"),
    ("IDENT", r"[A-Za-z_][A-Za-z0-9_]*"),
    ("EQ", r"=="),
    ("ASSIGN", r"="),
    ("MUL", r"\*"),
    ("DIV", r"/"),
    ("MINUS", r"-"),
    ("GT", r">"),
    ("LT", r"<"),
    ("SEMICOLON", r";"),
    ("COMMA", r","),
    ("COLON", r":"),
    ("DOT", r"\."),
    ("LPAREN", r"\("),
    ("RPAREN", r"\)"),
    ("LBRACE", r"\{"),
    ("RBRACE", r"\}"),
    ("LBRACKET", r"\["),
    ("RBRACKET", r"\]"),
    ("MISMATCH", r"."),
)

_MASTER_PATTERN = re.compile(
    "|".join(f"(?P<{name}>{pattern})" for name, pattern in _TOKEN_SPEC)
)
_NEWLINE_RE = re.compile(r"\r\n|\n|\r")
_ESCAPE_MAP = {
    "n": "\n",
    "t": "\t",
    "r": "\r",
    '"': '"',
    "\\": "\\",
}


@dataclass(frozen=True)
class Token:
    """Single lexical token produced by the Zara lexer."""

    type: TokenType
    lexeme: str
    line: int
    column: int
    literal: Any = None


@dataclass(frozen=True)
class LexicalError:
    """Details for a single lexical error found while scanning."""

    message: str
    line: int
    column: int
    lexeme: str = ""
    source_line: str = ""

    def __str__(self) -> str:
        return f"line {self.line}, col {self.column}: {self.message}"


class LexerError(Exception):
    """Raised when lexical analysis encounters one or more invalid tokens."""

    def __init__(self, errors: list[LexicalError]) -> None:
        self.errors = tuple(errors)
        summary = "; ".join(str(err) for err in self.errors)
        super().__init__(f"Lexical error(s): {summary}")


def _unescape_string(lexeme: str) -> str:
    """Decode escape sequences inside a Zara string literal."""
    inner = lexeme[1:-1]
    chars: list[str] = []
    i = 0
    while i < len(inner):
        ch = inner[i]
        if ch == "\\" and i + 1 < len(inner):
            nxt = inner[i + 1]
            chars.append(_ESCAPE_MAP.get(nxt, "\\" + nxt))
            i += 2
        else:
            chars.append(ch)
            i += 1
    return "".join(chars)


class Lexer:
    """Scans Zara source code into a list of tokens."""

    def __init__(self, source: str) -> None:
        self.source = source
        self._lines = source.splitlines()
        self.errors: list[LexicalError] = []

    def _source_line(self, line: int) -> str:
        if 1 <= line <= len(self._lines):
            return self._lines[line - 1]
        return ""

    def _record_error(self, message: str, line: int, column: int, lexeme: str) -> None:
        self.errors.append(
            LexicalError(
                message=message,
                line=line,
                column=column,
                lexeme=lexeme,
                source_line=self._source_line(line),
            )
        )

    @staticmethod
    def _advance_lines(lexeme: str, start_offset: int, line: int, line_start: int) -> tuple[int, int]:
        last_nl = None
        nl_count = 0
        for nl in _NEWLINE_RE.finditer(lexeme):
            nl_count += 1
            last_nl = nl
        if last_nl is not None:
            return line + nl_count, start_offset + last_nl.end()
        return line, line_start

    def tokenize(self, *, raise_on_error: bool = True) -> list[Token]:
        """Tokenize the input source and append an EOF token.

        When ``raise_on_error`` is True, raises ``LexerError`` after scanning
        the full input so all lexical problems are collected in ``self.errors``.
        """
        self.errors = []
        tokens: list[Token] = []
        line = 1
        line_start = 0

        for match in _MASTER_PATTERN.finditer(self.source):
            kind = match.lastgroup
            lexeme = match.group()
            start = match.start()
            column = start - line_start + 1

            if kind in ("WHITESPACE", "LINE_COMMENT"):
                continue

            if kind == "NEWLINE":
                line += 1
                line_start = match.end()
                continue

            if kind == "BLOCK_COMMENT":
                line, line_start = self._advance_lines(lexeme, start, line, line_start)
                continue

            if kind == "UNCLOSED_BLOCK_COMMENT":
                self._record_error("Unterminated block comment", line, column, lexeme)
                line, line_start = self._advance_lines(lexeme, start, line, line_start)
                continue

            if kind == "STRING_LITERAL":
                tokens.append(
                    Token(
                        type=TokenType.STRING_LITERAL,
                        lexeme=lexeme,
                        line=line,
                        column=column,
                        literal=_unescape_string(lexeme),
                    )
                )
                continue

            if kind == "UNCLOSED_STRING":
                self._record_error("Unterminated string literal", line, column, lexeme)
                continue

            if kind == "MALFORMED_NUMBER":
                self._record_error(f"Malformed number literal '{lexeme}'", line, column, lexeme)
                continue

            if kind == "FLOAT_LITERAL":
                tokens.append(
                    Token(
                        type=TokenType.FLOAT_LITERAL,
                        lexeme=lexeme,
                        line=line,
                        column=column,
                        literal=float(lexeme),
                    )
                )
                continue

            if kind == "INT_LITERAL":
                tokens.append(
                    Token(
                        type=TokenType.INT_LITERAL,
                        lexeme=lexeme,
                        line=line,
                        column=column,
                        literal=int(lexeme),
                    )
                )
                continue

            if kind == "IDENT":
                token_type = KEYWORDS.get(lexeme, TokenType.IDENTIFIER)
                tokens.append(Token(type=token_type, lexeme=lexeme, line=line, column=column))
                continue

            if kind in _SIMPLE_TOKENS:
                tokens.append(
                    Token(type=_SIMPLE_TOKENS[kind], lexeme=lexeme, line=line, column=column)
                )
                continue

            # MISMATCH fallback
            self._record_error(f"Unexpected character '{lexeme}'", line, column, lexeme)

        eof_column = len(self.source) - line_start + 1
        tokens.append(Token(type=TokenType.EOF, lexeme="", line=line, column=eof_column))

        if raise_on_error and self.errors:
            raise LexerError(self.errors)

        return tokens


def tokenize(source: str, *, raise_on_error: bool = True) -> list[Token]:
    """Convenience helper to tokenize Zara source text in one call."""
    return Lexer(source).tokenize(raise_on_error=raise_on_error)


def format_tokens(tokens: list[Token], *, include_eof: bool = True) -> str:
    """Format a token list as a plain-text table."""
    rows_src = tokens if include_eof else [t for t in tokens if t.type != TokenType.EOF]
    headers = ("Line", "Col", "Type", "Lexeme", "Literal")
    rows = [
        (
            str(tok.line),
            str(tok.column),
            tok.type.value,
            repr(tok.lexeme) if tok.lexeme else "<EOF>",
            repr(tok.literal) if tok.literal is not None else "-",
        )
        for tok in rows_src
    ]

    widths = [
        max([len(headers[i])] + [len(row[i]) for row in rows])
        for i in range(len(headers))
    ]

    def fmt_row(cols: tuple[str, ...]) -> str:
        return " | ".join(cols[i].ljust(widths[i]) for i in range(len(cols)))

    divider = "-+-".join("-" * w for w in widths)
    lines = [fmt_row(headers), divider]
    lines.extend(fmt_row(row) for row in rows)
    return "\n".join(lines)


def format_errors(errors: list[LexicalError]) -> str:
    """Format lexical errors with optional source line pointers."""
    parts: list[str] = []
    for err in errors:
        parts.append(f"[Lexer] {err}")
        if err.source_line:
            indent = "".join("\t" if ch == "\t" else " " for ch in err.source_line[: max(0, err.column - 1)])
            parts.append(f"  {err.source_line}")
            parts.append(f"  {indent}^")
    return "\n".join(parts)
