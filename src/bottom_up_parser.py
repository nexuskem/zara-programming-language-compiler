"""Bottom-up Shift-Reduce (LR) parser for Zara expressions and control flow."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Optional

from src.lexer import Lexer, Token, TokenType
from src.parser import (
    ASTNode,
    ArrayLiteral,
    AssignExpr,
    BinaryExpr,
    BlockStmt,
    CallExpr,
    ClassDecl,
    DoWhileStmt,
    Expr,
    ExprStmt,
    ForStmt,
    FunctionDecl,
    IdentifierExpr,
    IfStmt,
    IndexExpr,
    LiteralExpr,
    MemberExpr,
    MethodDecl,
    NewExpr,
    Parameter,
    Program,
    ReturnStmt,
    Statement,
    SuperExpr,
    SyntaxErrorItem,
    ThisExpr,
    TypeSpec,
    UnaryExpr,
    VarDecl,
    WhileStmt,
)
from src.symbol_table import SymbolKind, SymbolTable, SymbolTableError


@dataclass(frozen=True)
class TraceStep:
    """Single step in a bottom-up shift-reduce parse trace."""

    step: int
    action: str  # "SHIFT", "REDUCE", "ACCEPT", "ERROR"
    stack: str
    lookahead: str
    production: str = ""


class BottomUpParseError(Exception):
    """Raised when bottom-up parsing encounters a syntax error."""

    def __init__(self, errors: list[SyntaxErrorItem], trace: list[TraceStep]) -> None:
        self.errors = tuple(errors)
        self.trace = tuple(trace)
        super().__init__("Bottom-up syntax error(s): " + "; ".join(str(e) for e in self.errors))


@dataclass(frozen=True)
class _StackSymbol:
    """Entry pushed onto the LR parse stack (either a terminal Token or a nonterminal)."""

    symbol: str
    value: Any
    line: int
    column: int


@dataclass(frozen=True)
class _Production:
    """Context-free grammar production rule A -> rhs."""

    lhs: str
    rhs: tuple[str, ...]
    build: Callable[[list[_StackSymbol]], Any]

    def format_rule(self) -> str:
        rhs_str = " ".join(self.rhs) if self.rhs else "ε"
        return f"{self.lhs} -> {rhs_str}"


_LVALUE_NODES = (IdentifierExpr, IndexExpr, MemberExpr)

_STATEMENT_STARTERS = {
    "LBRACE",
    "IF",
    "DO",
    "WHILE",
    "FOR",
    "RETURN",
    "INTEGER",
    "FLOAT",
    "STRING",
    "ARRAY",
    "STACK",
    "FUNCTION",
    "CLASS",
    "METHOD",
    "EOF",
}


def _tok_name(tok: Token) -> str:
    return tok.type.value


def _is_lvalue(node: Any) -> bool:
    return isinstance(node, _LVALUE_NODES)


def _ensure_stmt(node: Any) -> Statement:
    if isinstance(node, Statement):
        return node
    if isinstance(node, ASTNode):
        return BlockStmt((node,), line=node.line, column=node.column)
    return BlockStmt((), line=0, column=0)


class ShiftReduceParser:
    """Shift-Reduce (LR) parser for Zara declarations, expressions, and control flow.

    Conflict Resolution Strategy:
    1. Operator Precedence & Associativity (Shift/Reduce):
       - Precedence from highest to lowest:
         Primary/Postfix (`()`, `[]`, `.`) > Unary (`-`) > Multiplicative (`*`, `/`)
         > Subtractive (`-`) > Relational (`>`) > Equality (`==`) > Assignment (`=`).
       - Left-associative operators (`*`, `/`, `-`, `>`, `==`) REDUCE when the lookahead
         has equal or lower precedence.
       - Right-associative assignment (`=`) SHIFTS when the lookahead is `=` so
         `a = b = 1` parses as `a = (b = 1)`.
    2. Dangling `else` (Shift/Reduce):
       - When the stack top matches `IF LPAREN Expr RPAREN Stmt` and lookahead is `ELSE`,
         the parser explicitly chooses SHIFT over REDUCE (`IfStmt -> if ( Expr ) Stmt`),
         binding `else` to the nearest unmatched inner `if`.
    3. Declaration vs Assignment Disambiguation (Shift/Reduce):
       - When the stack has `TypeSpec IDENTIFIER`, the parser SHIFTS `[` or `=`
         rather than reducing `IDENTIFIER` into `PrimaryExpr`.
    4. `<` / `>` Disambiguation (Container Types vs Relational `>`):
       - Inside `Array<Type>` and `Stack<Type>`, `>` closes the container type spec rather
         than triggering relational reduction.
    """

    def __init__(
        self,
        tokens: list[Token],
        *,
        source: str = "",
        symbol_table: Optional[SymbolTable] = None,
    ) -> None:
        if not tokens or tokens[-1].type != TokenType.EOF:
            last = tokens[-1] if tokens else None
            tokens = [
                *tokens,
                Token(
                    TokenType.EOF,
                    "",
                    last.line if last else 1,
                    (last.column + len(last.lexeme)) if last else 1,
                ),
            ]
        self.tokens = tokens
        self._lines = source.splitlines() if source else []
        self.symbol_table = symbol_table
        self.pos = 0
        self.stack: list[_StackSymbol] = []
        self.trace: list[TraceStep] = []
        self.errors: list[SyntaxErrorItem] = []
        self._step_counter = 0
        self._productions = self._build_productions()

    def _current(self) -> Token:
        return self.tokens[self.pos]

    def _format_stack(self) -> str:
        if not self.stack:
            return "$"
        return "$ " + " ".join(item.symbol for item in self.stack)

    def _format_lookahead(self, tok: Token) -> str:
        if tok.type == TokenType.EOF:
            return "$"
        return f"{tok.type.value}({tok.lexeme})"

    def _record_trace(self, action: str, lookahead: Token, production: str = "") -> None:
        self._step_counter += 1
        self.trace.append(
            TraceStep(
                step=self._step_counter,
                action=action,
                stack=self._format_stack(),
                lookahead=self._format_lookahead(lookahead),
                production=production,
            )
        )

    def _record_error(self, message: str, tok: Optional[Token] = None) -> None:
        token = tok or self._current()
        src_line = (
            self._lines[token.line - 1]
            if 1 <= token.line <= len(self._lines)
            else ""
        )
        self.errors.append(
            SyntaxErrorItem(message, token.line, token.column, token.lexeme, src_line)
        )
        self._record_trace("ERROR", token, message)

    def _shift(self) -> _StackSymbol:
        tok = self._current()
        self._record_trace("SHIFT", tok)
        sym = _StackSymbol(
            symbol=_tok_name(tok),
            value=tok,
            line=tok.line,
            column=tok.column,
        )
        self.stack.append(sym)
        if tok.type != TokenType.EOF:
            self.pos += 1
        return sym

    def _reduce(self, prod: _Production) -> None:
        k = len(prod.rhs)
        matched = self.stack[-k:] if k > 0 else []
        if k > 0:
            del self.stack[-k:]
        node = prod.build(matched)
        if isinstance(node, ASTNode):
            line, col = node.line, node.column
        else:
            line = matched[0].line if matched else self._current().line
            col = matched[0].column if matched else self._current().column
        self.stack.append(_StackSymbol(symbol=prod.lhs, value=node, line=line, column=col))
        self._record_trace("REDUCE", self._current(), prod.format_rule())

    def _stack_ends_with(self, symbols: tuple[str, ...]) -> bool:
        n = len(symbols)
        if len(self.stack) < n:
            return False
        return all(self.stack[-n + i].symbol == symbols[i] for i in range(n))

    def _symbol_at_from_top(self, offset_from_top: int) -> Optional[str]:
        idx = len(self.stack) - 1 - offset_from_top
        if idx < 0:
            return None
        return self.stack[idx].symbol

    def _is_inside_subprogram_header(self) -> bool:
        """True if stack top is inside `FUNCTION IDENTIFIER LPAREN ...` or `METHOD IDENTIFIER LPAREN ...`."""
        depth = 0
        for idx in range(len(self.stack) - 1, -1, -1):
            sym = self.stack[idx].symbol
            if sym == "RPAREN":
                depth += 1
            elif sym == "LPAREN":
                if depth > 0:
                    depth -= 1
                else:
                    return (
                        idx >= 2
                        and self.stack[idx - 1].symbol == "IDENTIFIER"
                        and self.stack[idx - 2].symbol in ("FUNCTION", "METHOD")
                    )
        return False

    def _is_inside_class_body(self) -> bool:
        """Return True if the innermost unclosed `{` belongs to a `class` declaration."""
        brace_depth = 0
        for idx in range(len(self.stack) - 1, -1, -1):
            sym = self.stack[idx].symbol
            if sym == "RBRACE":
                brace_depth += 1
            elif sym == "LBRACE":
                if brace_depth > 0:
                    brace_depth -= 1
                else:
                    if idx >= 2 and self.stack[idx - 2].symbol == "CLASS":
                        return True
                    if (
                        idx >= 4
                        and self.stack[idx - 4].symbol == "CLASS"
                        and self.stack[idx - 2].symbol == "EXTENDS"
                    ):
                        return True
                    return False
        return False

    def _build_productions(self) -> list[_Production]:
        """Ordered LR grammar productions."""
        return [
            # --- Type Specifiers ---
            _Production(
                "TypeSpec",
                ("ARRAY", "LT", "TypeSpec", "GT"),
                lambda m: TypeSpec("Array", m[2].value, line=m[0].line, column=m[0].column),
            ),
            _Production(
                "TypeSpec",
                ("STACK", "LT", "TypeSpec", "GT"),
                lambda m: TypeSpec("Stack", m[2].value, line=m[0].line, column=m[0].column),
            ),
            _Production("TypeSpec", ("INTEGER",), lambda m: TypeSpec("Integer", line=m[0].line, column=m[0].column)),
            _Production("TypeSpec", ("FLOAT",), lambda m: TypeSpec("Float", line=m[0].line, column=m[0].column)),
            _Production("TypeSpec", ("STRING",), lambda m: TypeSpec("String", line=m[0].line, column=m[0].column)),
            _Production("TypeSpec", ("VOID",), lambda m: TypeSpec("Void", line=m[0].line, column=m[0].column)),

            # --- Variable Declarations ---
            _Production(
                "VarDeclCore",
                ("TypeSpec", "IDENTIFIER", "LBRACKET", "Expr", "RBRACKET", "ASSIGN", "Expr"),
                lambda m: VarDecl(m[0].value, m[1].value.lexeme, m[3].value, m[6].value, line=m[0].line, column=m[0].column),
            ),
            _Production(
                "VarDeclCore",
                ("TypeSpec", "IDENTIFIER", "LBRACKET", "Expr", "RBRACKET"),
                lambda m: VarDecl(m[0].value, m[1].value.lexeme, m[3].value, None, line=m[0].line, column=m[0].column),
            ),
            _Production(
                "VarDeclCore",
                ("TypeSpec", "IDENTIFIER", "ASSIGN", "Expr"),
                lambda m: VarDecl(m[0].value, m[1].value.lexeme, None, m[3].value, line=m[0].line, column=m[0].column),
            ),
            _Production(
                "VarDeclCore",
                ("TypeSpec", "IDENTIFIER"),
                lambda m: VarDecl(m[0].value, m[1].value.lexeme, None, None, line=m[0].line, column=m[0].column),
            ),

            # --- Parameters ---
            _Production(
                "Param",
                ("TypeSpec", "IDENTIFIER"),
                lambda m: Parameter(m[1].value.lexeme, m[0].value, line=m[0].line, column=m[0].column),
            ),
            _Production("ParamList", ("ParamList", "COMMA", "Param"), lambda m: [*m[0].value, m[2].value]),
            _Production("ParamList", ("Param",), lambda m: [m[0].value]),

            # --- Primary & Grouping ---
            _Production("PrimaryExpr", ("INT_LITERAL",), lambda m: LiteralExpr(m[0].value.literal, "Integer", line=m[0].line, column=m[0].column)),
            _Production("PrimaryExpr", ("FLOAT_LITERAL",), lambda m: LiteralExpr(m[0].value.literal, "Float", line=m[0].line, column=m[0].column)),
            _Production("PrimaryExpr", ("STRING_LITERAL",), lambda m: LiteralExpr(m[0].value.literal, "String", line=m[0].line, column=m[0].column)),
            _Production("PrimaryExpr", ("IDENTIFIER",), lambda m: IdentifierExpr(m[0].value.lexeme, line=m[0].line, column=m[0].column)),
            _Production("PrimaryExpr", ("THIS",), lambda m: ThisExpr(line=m[0].line, column=m[0].column)),
            _Production("PrimaryExpr", ("SUPER",), lambda m: SuperExpr(line=m[0].line, column=m[0].column)),
            _Production("PrimaryExpr", ("LPAREN", "Expr", "RPAREN"), lambda m: m[1].value),
            _Production(
                "PrimaryExpr",
                ("NEW", "IDENTIFIER", "LPAREN", "ArgList", "RPAREN"),
                lambda m: NewExpr(m[1].value.lexeme, tuple(m[3].value), line=m[0].line, column=m[0].column),
            ),
            _Production(
                "PrimaryExpr",
                ("NEW", "IDENTIFIER", "LPAREN", "RPAREN"),
                lambda m: NewExpr(m[1].value.lexeme, (), line=m[0].line, column=m[0].column),
            ),
            _Production("PrimaryExpr", ("LBRACKET", "ArgList", "RBRACKET"), lambda m: ArrayLiteral(tuple(m[1].value), line=m[0].line, column=m[0].column)),
            _Production("PrimaryExpr", ("LBRACKET", "RBRACKET"), lambda m: ArrayLiteral((), line=m[0].line, column=m[0].column)),

            # --- Postfix Operations ---
            _Production("PostfixExpr", ("PostfixExpr", "LPAREN", "ArgList", "RPAREN"), lambda m: CallExpr(m[0].value, tuple(m[2].value), line=m[0].line, column=m[0].column)),
            _Production("PostfixExpr", ("PostfixExpr", "LPAREN", "RPAREN"), lambda m: CallExpr(m[0].value, (), line=m[0].line, column=m[0].column)),
            _Production("PostfixExpr", ("PostfixExpr", "LBRACKET", "Expr", "RBRACKET"), lambda m: IndexExpr(m[0].value, m[2].value, line=m[0].line, column=m[0].column)),
            _Production("PostfixExpr", ("PostfixExpr", "DOT", "IDENTIFIER"), lambda m: MemberExpr(m[0].value, m[2].value.lexeme, line=m[0].line, column=m[0].column)),
            _Production("PostfixExpr", ("PrimaryExpr",), lambda m: m[0].value),

            # --- Argument Lists ---
            _Production("ArgList", ("ArgList", "COMMA", "Expr"), lambda m: [*m[0].value, m[2].value]),
            _Production("ArgList", ("Expr",), lambda m: [m[0].value]),

            # --- Unary ---
            _Production("UnaryExpr", ("MINUS", "UnaryExpr"), lambda m: UnaryExpr("-", m[1].value, line=m[0].line, column=m[0].column)),
            _Production("UnaryExpr", ("PostfixExpr",), lambda m: m[0].value),

            # --- Multiplicative (*, /) ---
            _Production("MulExpr", ("MulExpr", "MUL", "UnaryExpr"), lambda m: BinaryExpr(m[0].value, "*", m[2].value, line=m[0].line, column=m[0].column)),
            _Production("MulExpr", ("MulExpr", "DIV", "UnaryExpr"), lambda m: BinaryExpr(m[0].value, "/", m[2].value, line=m[0].line, column=m[0].column)),
            _Production("MulExpr", ("UnaryExpr",), lambda m: m[0].value),

            # --- Subtractive (-) ---
            _Production("SubExpr", ("SubExpr", "MINUS", "MulExpr"), lambda m: BinaryExpr(m[0].value, "-", m[2].value, line=m[0].line, column=m[0].column)),
            _Production("SubExpr", ("MulExpr",), lambda m: m[0].value),

            # --- Relational (>) ---
            _Production("RelExpr", ("RelExpr", "GT", "SubExpr"), lambda m: BinaryExpr(m[0].value, ">", m[2].value, line=m[0].line, column=m[0].column)),
            _Production("RelExpr", ("SubExpr",), lambda m: m[0].value),

            # --- Equality (==) ---
            _Production("EqExpr", ("EqExpr", "EQ", "RelExpr"), lambda m: BinaryExpr(m[0].value, "==", m[2].value, line=m[0].line, column=m[0].column)),
            _Production("EqExpr", ("RelExpr",), lambda m: m[0].value),

            # --- Assignment (=, right-associative) ---
            _Production("AssignExpr", ("EqExpr", "ASSIGN", "AssignExpr"), lambda m: AssignExpr(m[0].value, m[2].value, line=m[0].line, column=m[0].column)),
            _Production("AssignExpr", ("EqExpr",), lambda m: m[0].value),
            _Production("Expr", ("AssignExpr",), lambda m: m[0].value),

            # --- Statements & Control Flow ---
            _Production("BlockStmt", ("LBRACE", "StmtList", "RBRACE"), lambda m: BlockStmt(tuple(m[1].value), line=m[0].line, column=m[0].column)),
            _Production("BlockStmt", ("LBRACE", "RBRACE"), lambda m: BlockStmt((), line=m[0].line, column=m[0].column)),
            _Production("Stmt", ("BlockStmt",), lambda m: m[0].value),
            _Production("Stmt", ("VarDeclCore", "SEMICOLON"), lambda m: m[0].value),
            _Production(
                "Stmt",
                ("IF", "LPAREN", "Expr", "RPAREN", "Stmt", "ELSE", "Stmt"),
                lambda m: IfStmt(m[2].value, _ensure_stmt(m[4].value), _ensure_stmt(m[6].value), line=m[0].line, column=m[0].column),
            ),
            _Production(
                "Stmt",
                ("IF", "LPAREN", "Expr", "RPAREN", "Stmt"),
                lambda m: IfStmt(m[2].value, _ensure_stmt(m[4].value), None, line=m[0].line, column=m[0].column),
            ),
            _Production(
                "Stmt",
                ("DO", "Stmt", "WHILE", "LPAREN", "Expr", "RPAREN", "SEMICOLON"),
                lambda m: DoWhileStmt(_ensure_stmt(m[1].value), m[4].value, line=m[0].line, column=m[0].column),
            ),
            _Production(
                "Stmt",
                ("WHILE", "LPAREN", "Expr", "RPAREN", "Stmt"),
                lambda m: WhileStmt(m[2].value, _ensure_stmt(m[4].value), line=m[0].line, column=m[0].column),
            ),
            _Production("ForInit", ("VarDeclCore",), lambda m: m[0].value),
            _Production("ForInit", ("Expr",), lambda m: m[0].value),
            _Production(
                "Stmt",
                ("FOR", "LPAREN", "ForInit", "SEMICOLON", "Expr", "SEMICOLON", "Expr", "RPAREN", "Stmt"),
                lambda m: ForStmt(m[2].value, m[4].value, m[6].value, _ensure_stmt(m[8].value), line=m[0].line, column=m[0].column),
            ),
            _Production(
                "Stmt",
                ("FOR", "LPAREN", "SEMICOLON", "Expr", "SEMICOLON", "Expr", "RPAREN", "Stmt"),
                lambda m: ForStmt(None, m[3].value, m[5].value, _ensure_stmt(m[7].value), line=m[0].line, column=m[0].column),
            ),
            _Production(
                "Stmt",
                ("FOR", "LPAREN", "ForInit", "SEMICOLON", "SEMICOLON", "Expr", "RPAREN", "Stmt"),
                lambda m: ForStmt(m[2].value, None, m[5].value, _ensure_stmt(m[7].value), line=m[0].line, column=m[0].column),
            ),
            _Production(
                "Stmt",
                ("FOR", "LPAREN", "ForInit", "SEMICOLON", "Expr", "SEMICOLON", "RPAREN", "Stmt"),
                lambda m: ForStmt(m[2].value, m[4].value, None, _ensure_stmt(m[7].value), line=m[0].line, column=m[0].column),
            ),
            _Production(
                "Stmt",
                ("FOR", "LPAREN", "ForInit", "SEMICOLON", "SEMICOLON", "RPAREN", "Stmt"),
                lambda m: ForStmt(m[2].value, None, None, _ensure_stmt(m[6].value), line=m[0].line, column=m[0].column),
            ),
            _Production(
                "Stmt",
                ("FOR", "LPAREN", "SEMICOLON", "Expr", "SEMICOLON", "RPAREN", "Stmt"),
                lambda m: ForStmt(None, m[3].value, None, _ensure_stmt(m[6].value), line=m[0].line, column=m[0].column),
            ),
            _Production(
                "Stmt",
                ("FOR", "LPAREN", "SEMICOLON", "SEMICOLON", "Expr", "RPAREN", "Stmt"),
                lambda m: ForStmt(None, None, m[4].value, _ensure_stmt(m[6].value), line=m[0].line, column=m[0].column),
            ),
            _Production(
                "Stmt",
                ("FOR", "LPAREN", "SEMICOLON", "SEMICOLON", "RPAREN", "Stmt"),
                lambda m: ForStmt(None, None, None, _ensure_stmt(m[5].value), line=m[0].line, column=m[0].column),
            ),
            _Production("Stmt", ("RETURN", "Expr", "SEMICOLON"), lambda m: ReturnStmt(m[1].value, line=m[0].line, column=m[0].column)),
            _Production("Stmt", ("RETURN", "SEMICOLON"), lambda m: ReturnStmt(None, line=m[0].line, column=m[0].column)),
            _Production("Stmt", ("Expr", "SEMICOLON"), lambda m: ExprStmt(m[0].value, line=m[0].line, column=m[0].column)),
            _Production("StmtList", ("StmtList", "Stmt"), lambda m: [*m[0].value, m[1].value]),
            _Production("StmtList", ("Stmt",), lambda m: [m[0].value]),

            # --- Subprograms & Classes ---
            _Production(
                "FunctionDecl",
                ("FUNCTION", "IDENTIFIER", "LPAREN", "ParamList", "RPAREN", "COLON", "TypeSpec", "BlockStmt"),
                lambda m: FunctionDecl(m[1].value.lexeme, tuple(m[3].value), m[6].value, m[7].value, line=m[0].line, column=m[0].column),
            ),
            _Production(
                "FunctionDecl",
                ("FUNCTION", "IDENTIFIER", "LPAREN", "RPAREN", "COLON", "TypeSpec", "BlockStmt"),
                lambda m: FunctionDecl(m[1].value.lexeme, (), m[5].value, m[6].value, line=m[0].line, column=m[0].column),
            ),
            _Production(
                "MethodDecl",
                ("METHOD", "IDENTIFIER", "LPAREN", "ParamList", "RPAREN", "COLON", "TypeSpec", "BlockStmt"),
                lambda m: MethodDecl(m[1].value.lexeme, tuple(m[3].value), m[6].value, m[7].value, line=m[0].line, column=m[0].column),
            ),
            _Production(
                "MethodDecl",
                ("METHOD", "IDENTIFIER", "LPAREN", "RPAREN", "COLON", "TypeSpec", "BlockStmt"),
                lambda m: MethodDecl(m[1].value.lexeme, (), m[5].value, m[6].value, line=m[0].line, column=m[0].column),
            ),
            _Production("ClassMember", ("MethodDecl",), lambda m: m[0].value),
            _Production("ClassMember", ("VarDeclCore", "SEMICOLON"), lambda m: m[0].value),
            _Production("ClassMemberList", ("ClassMemberList", "ClassMember"), lambda m: [*m[0].value, m[1].value]),
            _Production("ClassMemberList", ("ClassMember",), lambda m: [m[0].value]),
            _Production(
                "ClassDecl",
                ("CLASS", "IDENTIFIER", "EXTENDS", "IDENTIFIER", "LBRACE", "ClassMemberList", "RBRACE"),
                lambda m: ClassDecl(m[1].value.lexeme, m[3].value.lexeme, tuple(m[5].value), line=m[0].line, column=m[0].column),
            ),
            _Production(
                "ClassDecl",
                ("CLASS", "IDENTIFIER", "EXTENDS", "IDENTIFIER", "LBRACE", "RBRACE"),
                lambda m: ClassDecl(m[1].value.lexeme, m[3].value.lexeme, (), line=m[0].line, column=m[0].column),
            ),
            _Production(
                "ClassDecl",
                ("CLASS", "IDENTIFIER", "LBRACE", "ClassMemberList", "RBRACE"),
                lambda m: ClassDecl(m[1].value.lexeme, None, tuple(m[3].value), line=m[0].line, column=m[0].column),
            ),
            _Production(
                "ClassDecl",
                ("CLASS", "IDENTIFIER", "LBRACE", "RBRACE"),
                lambda m: ClassDecl(m[1].value.lexeme, None, (), line=m[0].line, column=m[0].column),
            ),

            # --- Top-Level Program Items ---
            _Production("TopItem", ("FunctionDecl",), lambda m: m[0].value),
            _Production("TopItem", ("ClassDecl",), lambda m: m[0].value),
            _Production("TopItem", ("Stmt",), lambda m: m[0].value),
            _Production("TopItemList", ("TopItemList", "TopItem"), lambda m: [*m[0].value, m[1].value]),
            _Production("TopItemList", ("TopItem",), lambda m: [m[0].value]),
        ]

    def _should_reduce(self, prod: _Production, lookahead: Token) -> bool:
        """LR action/disambiguation oracle resolving shift/reduce conflicts."""
        la = _tok_name(lookahead)
        lhs = prod.lhs
        rhs = prod.rhs

        if lhs == "TypeSpec":
            return True

        if lhs == "Param":
            if not self._is_inside_subprogram_header():
                return False
            if self.stack[-2].value.name == "Void":
                self._record_error("Subprogram parameter cannot have type 'Void'", lookahead)
            return True

        if lhs == "ParamList":
            if not self._is_inside_subprogram_header():
                return False
            if rhs == ("Param",):
                return self._symbol_at_from_top(1) == "LPAREN"
            return True

        if lhs == "VarDeclCore":
            if self._is_inside_subprogram_header():
                return False
            if rhs == ("TypeSpec", "IDENTIFIER"):
                if self.stack[-2].value.name == "Void":
                    self._record_error("Variable cannot have type 'Void'", lookahead)
                if la in ("LBRACKET", "ASSIGN"):
                    if la == "LBRACKET" and self.stack[-2].value.name != "Array":
                        self._record_error("Only 'Array' declarations can specify '[size]'", lookahead)
                    return False
            if rhs == ("TypeSpec", "IDENTIFIER", "LBRACKET", "Expr", "RBRACKET") and la == "ASSIGN":
                return False
            return True

        if lhs == "PrimaryExpr":
            if rhs == ("IDENTIFIER",):
                prev = self._symbol_at_from_top(1)
                if prev in ("TypeSpec", "FUNCTION", "METHOD", "CLASS", "EXTENDS", "NEW", "DOT"):
                    return False
            if rhs == ("LPAREN", "Expr", "RPAREN"):
                return self._symbol_at_from_top(3) not in ("IF", "WHILE")
            return True

        # Always reduce PostfixExpr handles; hold UnaryExpr -> PostfixExpr while (, [, . follow.
        if lhs == "PostfixExpr":
            return True

        if lhs == "UnaryExpr":
            if la in ("LPAREN", "LBRACKET", "DOT"):
                return False
            if rhs == ("MINUS", "UnaryExpr"):
                return self._symbol_at_from_top(2) != "SubExpr"
            return True

        if lhs == "MulExpr":
            return la not in ("LPAREN", "LBRACKET", "DOT")

        if lhs == "SubExpr":
            return la not in ("LPAREN", "LBRACKET", "DOT", "MUL", "DIV")

        if lhs == "RelExpr":
            return la not in ("LPAREN", "LBRACKET", "DOT", "MUL", "DIV", "MINUS")

        if lhs == "EqExpr":
            return la not in ("LPAREN", "LBRACKET", "DOT", "MUL", "DIV", "MINUS", "GT")

        if lhs == "AssignExpr":
            if rhs == ("EqExpr",):
                if la in ("LPAREN", "LBRACKET", "DOT", "MUL", "DIV", "MINUS", "GT", "EQ"):
                    return False
                if la == "ASSIGN":
                    top_val = self.stack[-1].value
                    if not _is_lvalue(top_val):
                        self._record_error("Invalid assignment target", lookahead)
                    return False
                return True
            if rhs == ("EqExpr", "ASSIGN", "AssignExpr"):
                return True

        if lhs == "Expr":
            return True

        if lhs == "ArgList":
            if rhs == ("Expr",):
                prev = self._symbol_at_from_top(1)
                prev2 = self._symbol_at_from_top(2)
                prev3 = self._symbol_at_from_top(3)
                is_call_arg = prev == "LPAREN" and prev2 == "PostfixExpr"
                is_new_arg = prev == "LPAREN" and prev2 == "IDENTIFIER" and prev3 == "NEW"
                is_array_elem = prev == "LBRACKET" and prev2 not in ("PrimaryExpr", "PostfixExpr", "IDENTIFIER")
                return is_call_arg or is_new_arg or is_array_elem
            return True

        if lhs == "ForInit":
            return self._symbol_at_from_top(1) == "LPAREN" and self._symbol_at_from_top(2) == "FOR"

        # Dangling-else resolution: SHIFT 'ELSE' onto 'IF ( Expr ) Stmt'
        if lhs == "Stmt" and rhs == ("IF", "LPAREN", "Expr", "RPAREN", "Stmt"):
            return la != "ELSE"

        if lhs == "ClassMember":
            return self._is_inside_class_body()

        if lhs == "ClassMemberList":
            if not self._is_inside_class_body():
                return False
            if rhs == ("ClassMember",):
                return self._symbol_at_from_top(1) == "LBRACE"
            return True

        if lhs == "Stmt":
            if rhs == ("BlockStmt",):
                return not (
                    self._symbol_at_from_top(1) == "TypeSpec"
                    and self._symbol_at_from_top(2) == "COLON"
                )
            if rhs == ("Expr", "SEMICOLON"):
                if self._stack_ends_with(("FOR", "LPAREN", "ForInit", "SEMICOLON", "Expr", "SEMICOLON")):
                    return False
                if self._stack_ends_with(("FOR", "LPAREN", "SEMICOLON", "Expr", "SEMICOLON")):
                    return False
            if rhs == ("VarDeclCore", "SEMICOLON") and self._is_inside_class_body():
                return False
            return True

        if lhs == "StmtList":
            if self._is_inside_class_body():
                return False
            if rhs == ("Stmt",):
                return self._symbol_at_from_top(1) == "LBRACE"
            return True

        if lhs == "TopItem":
            if rhs == ("Stmt",):
                if len(self.stack) == 1:
                    return True
                return len(self.stack) == 2 and self.stack[0].symbol == "TopItemList"
            return True

        if lhs == "TopItemList":
            if rhs == ("TopItem",):
                return len(self.stack) == 1
            return True

        return True

    def _find_reduction(self, lookahead: Token) -> Optional[_Production]:
        """Search productions for a valid handle on top of the stack."""
        if self._stack_ends_with(("IDENTIFIER",)):
            la = _tok_name(lookahead)
            prev_sym = self._symbol_at_from_top(1)
            prev2_sym = self._symbol_at_from_top(2)
            in_decl_paren = prev_sym == "LPAREN" and (
                self._is_inside_subprogram_header() or prev2_sym == "FOR"
            )
            is_class_type_decl = la == "IDENTIFIER" and (
                prev_sym in (
                    None,
                    "TopItemList",
                    "LBRACE",
                    "StmtList",
                    "ClassMemberList",
                    "COMMA",
                    "RPAREN",
                    "ELSE",
                    "DO",
                )
                or in_decl_paren
            )
            is_container_elem_type = la == "GT" and prev_sym == "LT"
            is_subprogram_return_type = la == "LBRACE" and prev_sym == "COLON"
            if is_class_type_decl or is_container_elem_type or is_subprogram_return_type:
                return _Production(
                    "TypeSpec",
                    ("IDENTIFIER",),
                    lambda m: TypeSpec(m[0].value.lexeme, line=m[0].line, column=m[0].column),
                )

        for prod in self._productions:
            if self._stack_ends_with(prod.rhs) and self._should_reduce(prod, lookahead):
                return prod
        return None

    def _can_accept(self, lookahead: Token) -> bool:
        if lookahead.type != TokenType.EOF:
            return False
        if not self.stack:
            return True
        return len(self.stack) == 1 and self.stack[0].symbol == "TopItemList"

    def _can_accept_expression(self, lookahead: Token) -> bool:
        return (
            lookahead.type == TokenType.EOF
            and len(self.stack) == 1
            and self.stack[0].symbol == "Expr"
        )

    def _panic_recover(self) -> bool:
        """Discard stack symbols and tokens until a safe statement boundary."""
        while self.stack and self.stack[-1].symbol not in ("TopItemList", "StmtList", "LBRACE", "ClassMemberList"):
            self.stack.pop()

        while self._current().type != TokenType.EOF:
            tok = self._current()
            if tok.type == TokenType.SEMICOLON:
                self.pos += 1
                return True
            if _tok_name(tok) in _STATEMENT_STARTERS:
                return True
            self.pos += 1
        return False

    def parse_expression(self, *, raise_on_error: bool = True) -> Optional[Expr]:
        """Parse a standalone expression using shift-reduce steps and record trace."""
        self.pos = 0
        self.stack = []
        self.trace = []
        self.errors = []
        self._step_counter = 0

        max_steps = max(200, len(self.tokens) * 30)
        steps = 0
        while steps < max_steps:
            steps += 1
            lookahead = self._current()

            if self._can_accept_expression(lookahead):
                self._record_trace("ACCEPT", lookahead, "Expr' -> Expr")
                result = self.stack[0].value
                if raise_on_error and self.errors:
                    raise BottomUpParseError(self.errors, self.trace)
                return result

            prod = self._find_reduction(lookahead)
            if prod is not None:
                self._reduce(prod)
                continue

            if lookahead.type == TokenType.EOF:
                self._record_error("Unexpected end of expression", lookahead)
                break

            self._shift()

        if raise_on_error and self.errors:
            raise BottomUpParseError(self.errors, self.trace)
        return None

    def parse(self, *, raise_on_error: bool = True) -> Program:
        """Parse the token stream into a Program AST with step-by-step LR trace."""
        self.pos = 0
        self.stack = []
        self.trace = []
        self.errors = []
        self._step_counter = 0
        start = self._current()

        max_steps = max(500, len(self.tokens) * 35)
        steps = 0
        while steps < max_steps:
            steps += 1
            lookahead = self._current()

            if self._can_accept(lookahead):
                self._record_trace("ACCEPT", lookahead, "Program -> TopItemList")
                items = tuple(self.stack[0].value) if self.stack else ()
                program = Program(items, line=start.line, column=start.column)
                if self.symbol_table is not None:
                    self._populate_symbol_table(program)
                if raise_on_error and self.errors:
                    raise BottomUpParseError(self.errors, self.trace)
                return program

            prod = self._find_reduction(lookahead)
            if prod is not None:
                self._reduce(prod)
                continue

            if lookahead.type == TokenType.EOF:
                top = self.stack[-1].symbol if self.stack else "<empty>"
                self._record_error(f"Unexpected end of input while parsing '{top}'", lookahead)
                if not self._panic_recover():
                    break
                continue

            if self._is_invalid_shift(lookahead):
                self._record_error(f"Unexpected token {lookahead.lexeme!r}", lookahead)
                if not self._panic_recover():
                    break
                continue

            self._shift()

        items = tuple(self.stack[0].value) if (self.stack and self.stack[0].symbol == "TopItemList") else ()
        program = Program(items, line=start.line, column=start.column)
        if raise_on_error and self.errors:
            raise BottomUpParseError(self.errors, self.trace)
        return program

    def _is_invalid_shift(self, lookahead: Token) -> bool:
        """Detect syntax errors before shifting an invalid token."""
        la = _tok_name(lookahead)
        if not self.stack:
            return la in ("RBRACE", "RPAREN", "RBRACKET", "ELSE", "SEMICOLON", "COMMA", "COLON")

        top = self.stack[-1].symbol
        if top == "VarDeclCore" and la != "SEMICOLON":
            return True

        if top == "Expr" and la in (
            "INTEGER",
            "FLOAT",
            "STRING",
            "ARRAY",
            "STACK",
            "FUNCTION",
            "CLASS",
            "IF",
            "DO",
            "WHILE",
            "FOR",
            "RETURN",
            "RBRACE",
            "LBRACE",
        ):
            return True

        if (
            self._stack_ends_with(("FOR", "LPAREN", "ForInit", "SEMICOLON", "Expr"))
            or self._stack_ends_with(("FOR", "LPAREN", "SEMICOLON", "Expr"))
        ) and la == "RPAREN":
            return True

        if self._stack_ends_with(("DO", "Stmt", "WHILE", "LPAREN", "Expr", "RPAREN")) and la != "SEMICOLON":
            return True

        if (
            self._stack_ends_with(("FUNCTION", "IDENTIFIER", "LPAREN", "ParamList", "RPAREN"))
            or self._stack_ends_with(("FUNCTION", "IDENTIFIER", "LPAREN", "RPAREN"))
            or self._stack_ends_with(("METHOD", "IDENTIFIER", "LPAREN", "ParamList", "RPAREN"))
            or self._stack_ends_with(("METHOD", "IDENTIFIER", "LPAREN", "RPAREN"))
        ) and la != "COLON":
            return True

        if la == "RBRACE" and not any(s.symbol == "LBRACE" for s in self.stack):
            return True

        return False

    def _populate_symbol_table(self, program: Program) -> None:
        """Record top-level and nested declarations in the optional SymbolTable."""
        if self.symbol_table is None:
            return
        symtab = self.symbol_table

        def safe_add(*args: Any, **kwargs: Any) -> None:
            try:
                symtab.add(*args, **kwargs)
            except SymbolTableError:
                pass

        def add_var(node: VarDecl) -> None:
            size: Optional[int] = None
            if isinstance(node.array_size, LiteralExpr) and isinstance(node.array_size.value, int):
                size = node.array_size.value
            elif isinstance(node.initializer, ArrayLiteral):
                size = len(node.initializer.elements)
            safe_add(
                node.name,
                node.type_spec.to_string(),
                kind=SymbolKind.VARIABLE,
                size=size,
                initialized=node.initializer is not None or size is not None,
                line=node.line,
                column=node.column,
            )

        def visit_subprogram(
            name: str,
            params: tuple[Parameter, ...],
            return_type: TypeSpec,
            body: BlockStmt,
            kind: SymbolKind,
            line: int,
            column: int,
        ) -> None:
            safe_add(
                name,
                return_type.to_string(),
                kind=kind,
                parameters=[(p.name, p.type_spec.to_string()) for p in params],
                return_type=return_type.to_string(),
                initialized=True,
                line=line,
                column=column,
            )
            symtab.enter_scope(name)
            try:
                for p in params:
                    safe_add(
                        p.name,
                        p.type_spec.to_string(),
                        kind=SymbolKind.PARAMETER,
                        initialized=True,
                        line=p.line,
                        column=p.column,
                    )
                for stmt in body.statements:
                    visit_stmt(stmt)
            finally:
                symtab.exit_scope()

        def visit_stmt(node: ASTNode, *, branch_label: str = "block") -> None:
            if isinstance(node, VarDecl):
                add_var(node)
            elif isinstance(node, BlockStmt):
                symtab.enter_scope(f"{symtab.current_scope}#{branch_label}@{node.line}")
                try:
                    for stmt in node.statements:
                        visit_stmt(stmt)
                finally:
                    symtab.exit_scope()
            elif isinstance(node, IfStmt):
                visit_stmt(node.then_branch, branch_label="if")
                if node.else_branch is not None:
                    visit_stmt(node.else_branch, branch_label="else")
            elif isinstance(node, DoWhileStmt):
                visit_stmt(node.body, branch_label="do")
            elif isinstance(node, WhileStmt):
                visit_stmt(node.body, branch_label="while")
            elif isinstance(node, ForStmt):
                symtab.enter_scope(f"{symtab.current_scope}#for@{node.line}")
                try:
                    if isinstance(node.init, VarDecl):
                        add_var(node.init)
                    if isinstance(node.body, BlockStmt):
                        for stmt in node.body.statements:
                            visit_stmt(stmt)
                    else:
                        visit_stmt(node.body, branch_label="for")
                finally:
                    symtab.exit_scope()

        for item in program.body:
            if isinstance(item, FunctionDecl):
                visit_subprogram(
                    item.name,
                    item.parameters,
                    item.return_type,
                    item.body,
                    SymbolKind.FUNCTION,
                    item.line,
                    item.column,
                )
            elif isinstance(item, ClassDecl):
                symtab.enter_scope(f"class:{item.name}")
                try:
                    for member in item.members:
                        if isinstance(member, MethodDecl):
                            visit_subprogram(
                                member.name,
                                member.parameters,
                                member.return_type,
                                member.body,
                                SymbolKind.METHOD,
                                member.line,
                                member.column,
                            )
                        else:
                            add_var(member)
                finally:
                    symtab.exit_scope()
            else:
                visit_stmt(item)


def parse_source_bottom_up(
    source: str,
    *,
    symbol_table: Optional[SymbolTable] = None,
    raise_on_error: bool = True,
) -> tuple[Program, list[TraceStep]]:
    """Lex and parse Zara source code bottom-up, returning (Program, trace)."""
    tokens = Lexer(source).tokenize(raise_on_error=True)
    parser = ShiftReduceParser(tokens, source=source, symbol_table=symbol_table)
    program = parser.parse(raise_on_error=raise_on_error)
    return program, parser.trace


def format_trace(trace: list[TraceStep] | tuple[TraceStep, ...], *, limit: Optional[int] = None) -> str:
    """Format shift-reduce parser trace steps into an aligned ASCII table."""
    steps = list(trace)
    truncated = False
    if limit is not None and len(steps) > limit:
        steps = steps[:limit]
        truncated = True

    header = f"{'STEP':<5} | {'ACTION':<7} | {'LOOKAHEAD':<20} | {'STACK':<42} | PRODUCTION"
    sep = "-" * len(header)
    lines = [header, sep]
    for item in steps:
        stack_disp = item.stack if len(item.stack) <= 42 else "..." + item.stack[-39:]
        lines.append(
            f"{item.step:<5} | {item.action:<7} | {item.lookahead:<20} | {stack_disp:<42} | {item.production}"
        )
    if truncated:
        lines.append(f"... ({len(trace) - len(steps)} more trace steps omitted)")
    return "\n".join(lines)