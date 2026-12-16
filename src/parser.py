"""Recursive descent (top-down) parser and AST nodes for Zara."""

from __future__ import annotations

from dataclasses import dataclass, field, fields, is_dataclass
from typing import Any, Callable, Optional

from src.lexer import Lexer, Token, TokenType
from src.symbol_table import SymbolKind, SymbolTable, SymbolTableError

# Tokens where panic-mode recovery stops so we can resume parsing cleanly.
_SYNC_TOKENS = {
    TokenType.RBRACE,
    TokenType.FUNCTION,
    TokenType.METHOD,
    TokenType.CLASS,
    TokenType.IF,
    TokenType.DO,
    TokenType.WHILE,
    TokenType.FOR,
    TokenType.RETURN,
    TokenType.INTEGER,
    TokenType.FLOAT,
    TokenType.STRING,
    TokenType.ARRAY,
    TokenType.STACK,
}


@dataclass(frozen=True)
class ASTNode:
    line: int = field(default=0, kw_only=True)
    column: int = field(default=0, kw_only=True)


@dataclass(frozen=True)
class TypeSpec(ASTNode):
    name: str
    element_type: Optional[TypeSpec] = None

    def to_string(self) -> str:
        if self.element_type is not None:
            return f"{self.name}<{self.element_type.to_string()}>"
        return self.name


@dataclass(frozen=True)
class Parameter(ASTNode):
    name: str
    type_spec: TypeSpec


@dataclass(frozen=True)
class Program(ASTNode):
    body: tuple[ASTNode, ...]


@dataclass(frozen=True)
class VarDecl(ASTNode):
    type_spec: TypeSpec
    name: str
    array_size: Optional[Expr] = None
    initializer: Optional[Expr] = None


@dataclass(frozen=True)
class FunctionDecl(ASTNode):
    name: str
    parameters: tuple[Parameter, ...]
    return_type: TypeSpec
    body: BlockStmt


@dataclass(frozen=True)
class MethodDecl(ASTNode):
    name: str
    parameters: tuple[Parameter, ...]
    return_type: TypeSpec
    body: BlockStmt


@dataclass(frozen=True)
class ClassDecl(ASTNode):
    name: str
    superclass: Optional[str]
    members: tuple[VarDecl | MethodDecl, ...]


@dataclass(frozen=True)
class Statement(ASTNode):
    pass


@dataclass(frozen=True)
class BlockStmt(Statement):
    statements: tuple[ASTNode, ...]


@dataclass(frozen=True)
class IfStmt(Statement):
    condition: Expr
    then_branch: Statement
    else_branch: Optional[Statement] = None


@dataclass(frozen=True)
class DoWhileStmt(Statement):
    body: Statement
    condition: Expr


@dataclass(frozen=True)
class WhileStmt(Statement):
    condition: Expr
    body: Statement


@dataclass(frozen=True)
class ForStmt(Statement):
    init: Optional[VarDecl | Expr]
    condition: Optional[Expr]
    update: Optional[Expr]
    body: Statement


@dataclass(frozen=True)
class ReturnStmt(Statement):
    value: Optional[Expr] = None


@dataclass(frozen=True)
class ExprStmt(Statement):
    expression: Expr


@dataclass(frozen=True)
class Expr(ASTNode):
    pass


@dataclass(frozen=True)
class AssignExpr(Expr):
    target: Expr
    value: Expr


@dataclass(frozen=True)
class BinaryExpr(Expr):
    left: Expr
    operator: str
    right: Expr


@dataclass(frozen=True)
class UnaryExpr(Expr):
    operator: str
    operand: Expr


@dataclass(frozen=True)
class CallExpr(Expr):
    callee: Expr
    arguments: tuple[Expr, ...]


@dataclass(frozen=True)
class IndexExpr(Expr):
    target: Expr
    index: Expr


@dataclass(frozen=True)
class MemberExpr(Expr):
    object_expr: Expr
    member: str


@dataclass(frozen=True)
class NewExpr(Expr):
    class_name: str
    arguments: tuple[Expr, ...]


@dataclass(frozen=True)
class ArrayLiteral(Expr):
    elements: tuple[Expr, ...]


@dataclass(frozen=True)
class IdentifierExpr(Expr):
    name: str


@dataclass(frozen=True)
class LiteralExpr(Expr):
    value: Any
    literal_type: str


@dataclass(frozen=True)
class ThisExpr(Expr):
    pass


@dataclass(frozen=True)
class SuperExpr(Expr):
    pass


@dataclass(frozen=True)
class SyntaxErrorItem:
    message: str
    line: int
    column: int
    lexeme: str = ""
    source_line: str = ""

    def __str__(self) -> str:
        return f"line {self.line}, col {self.column}: {self.message}"


class ParseError(Exception):
    """Raised when parsing fails with one or more syntax errors."""

    def __init__(self, errors: list[SyntaxErrorItem]) -> None:
        self.errors = tuple(errors)
        super().__init__("Syntax error(s): " + "; ".join(str(e) for e in self.errors))


class _SyncPanic(Exception):
    """Internal signal to unwind to the next synchronization point."""


class Parser:
    """LL recursive descent parser for Zara tokens."""

    def __init__(
        self,
        tokens: list[Token],
        *,
        source: str = "",
        symbol_table: Optional[SymbolTable] = None,
    ) -> None:
        if not tokens or tokens[-1].type != TokenType.EOF:
            last = tokens[-1] if tokens else None
            tokens = [*tokens, Token(TokenType.EOF, "", last.line if last else 1, (last.column + len(last.lexeme)) if last else 1)]

        self.tokens = tokens
        self._lines = source.splitlines() if source else []
        self.symbol_table = symbol_table
        self.pos = 0
        self.errors: list[SyntaxErrorItem] = []

    def _current(self) -> Token:
        return self.tokens[self.pos]

    def _peek(self, offset: int = 1) -> Token:
        idx = self.pos + offset
        return self.tokens[idx] if idx < len(self.tokens) else self.tokens[-1]

    def _at_end(self) -> bool:
        return self._current().type == TokenType.EOF

    def _advance(self) -> Token:
        tok = self._current()
        if not self._at_end():
            self.pos += 1
        return tok

    def _check(self, *types: TokenType) -> bool:
        return self._current().type in types

    def _match(self, *types: TokenType) -> Optional[Token]:
        return self._advance() if self._check(*types) else None

    def _error(self, message: str, token: Optional[Token] = None) -> _SyncPanic:
        tok = token or self._current()
        src_line = self._lines[tok.line - 1] if 1 <= tok.line <= len(self._lines) else ""
        self.errors.append(SyntaxErrorItem(message, tok.line, tok.column, tok.lexeme, src_line))
        return _SyncPanic()

    def _expect(self, token_type: TokenType, message: str) -> Token:
        if self._check(token_type):
            return self._advance()
        tok = self._current()
        found = "<EOF>" if tok.type == TokenType.EOF else repr(tok.lexeme)
        raise self._error(f"{message} (found {found})", tok)

    def _synchronize(self) -> None:
        # Skip bad tokens up to a ';' or the start of the next statement/block.
        while not self._at_end():
            if self._current().type == TokenType.SEMICOLON:
                self._advance()
                return
            if self._current().type in _SYNC_TOKENS:
                return
            self._advance()

    def _recover(self, prev_pos: int, *, stop_on_top_level: bool = False) -> bool:
        """Synchronize after a syntax error; returns True if caller should exit its block."""
        self._synchronize()
        if stop_on_top_level and self._check(TokenType.FUNCTION, TokenType.CLASS):
            return True
        if self.pos == prev_pos and not self._at_end():
            self._advance()
        return False

    def _safe_add_symbol(self, *args: Any, **kwargs: Any) -> None:
        if self.symbol_table is None:
            return
        try:
            self.symbol_table.add(*args, **kwargs)
        except SymbolTableError:
            pass  # Class types and duplicate checks belong to semantic analysis (Week 5).

    def _add_var_symbol(self, decl: VarDecl) -> None:
        size: Optional[int] = None
        if isinstance(decl.array_size, LiteralExpr) and isinstance(decl.array_size.value, int):
            size = decl.array_size.value
        elif isinstance(decl.initializer, ArrayLiteral):
            size = len(decl.initializer.elements)
        self._safe_add_symbol(
            decl.name,
            decl.type_spec.to_string(),
            kind=SymbolKind.VARIABLE,
            size=size,
            initialized=decl.initializer is not None or size is not None,
            line=decl.line,
            column=decl.column,
        )

    def _add_subprogram_symbol(self, name: str, params: tuple[Parameter, ...], ret: TypeSpec, kind: SymbolKind, tok: Token) -> None:
        self._safe_add_symbol(
            name,
            ret.to_string(),
            kind=kind,
            parameters=[(p.name, p.type_spec.to_string()) for p in params],
            return_type=ret.to_string(),
            initialized=True,
            line=tok.line,
            column=tok.column,
        )

    def _enter_scope(self, name: str) -> bool:
        if self.symbol_table is None:
            return False
        self.symbol_table.enter_scope(name)
        return True

    def _exit_scope(self, entered: bool) -> None:
        if entered and self.symbol_table is not None:
            self.symbol_table.exit_scope()

    def parse(self, *, raise_on_error: bool = True) -> Program:
        """Parse the token stream into a Program AST."""
        self.pos = 0
        self.errors = []
        items: list[ASTNode] = []
        start = self._current()

        while not self._at_end():
            prev = self.pos
            try:
                if self._check(TokenType.CLASS):
                    items.append(self._parse_class())
                elif self._check(TokenType.FUNCTION):
                    items.append(self._parse_function())
                else:
                    items.append(self._parse_statement())
            except _SyncPanic:
                self._recover(prev)

        if raise_on_error and self.errors:
            raise ParseError(self.errors)
        return Program(tuple(items), line=start.line, column=start.column)

    def parse_expression(self, *, raise_on_error: bool = True) -> Optional[Expr]:
        """Parse a standalone expression."""
        self.pos = 0
        self.errors = []
        expr: Optional[Expr] = None
        try:
            expr = self._parse_assignment()
            self._expect(TokenType.EOF, "Expected end of expression")
        except _SyncPanic:
            expr = None
        if raise_on_error and self.errors:
            raise ParseError(self.errors)
        return expr

    def _starts_var_decl(self) -> bool:
        tok = self._current()
        if tok.type in (TokenType.INTEGER, TokenType.FLOAT, TokenType.STRING, TokenType.ARRAY, TokenType.STACK):
            return True
        # Two-token lookahead tells 'ClassName varName' apart from 'varName = ...'.
        return tok.type == TokenType.IDENTIFIER and self._peek().type == TokenType.IDENTIFIER

    def _parse_class(self) -> ClassDecl:
        cls_tok = self._expect(TokenType.CLASS, "Expected 'class'")
        name_tok = self._expect(TokenType.IDENTIFIER, "Expected class name")
        superclass = self._expect(TokenType.IDENTIFIER, "Expected superclass name").lexeme if self._match(TokenType.EXTENDS) else None
        self._expect(TokenType.LBRACE, "Expected '{' after class header")

        entered = self._enter_scope(f"class:{name_tok.lexeme}")
        members: list[VarDecl | MethodDecl] = []
        try:
            while not self._check(TokenType.RBRACE) and not self._at_end():
                prev = self.pos
                try:
                    if self._check(TokenType.METHOD):
                        members.append(self._parse_method())
                    elif self._starts_var_decl():
                        field_decl = self._parse_var_decl()
                        self._expect(TokenType.SEMICOLON, "Expected ';' after field declaration")
                        self._add_var_symbol(field_decl)
                        members.append(field_decl)
                    else:
                        raise self._error("Expected field or method declaration in class")
                except _SyncPanic:
                    if self._recover(prev, stop_on_top_level=True):
                        break
            self._expect(TokenType.RBRACE, "Expected '}' after class body")
        finally:
            self._exit_scope(entered)

        return ClassDecl(name_tok.lexeme, superclass, tuple(members), line=cls_tok.line, column=cls_tok.column)

    def _parse_function(self) -> FunctionDecl:
        tok = self._expect(TokenType.FUNCTION, "Expected 'function'")
        name, params, ret, body = self._parse_subprogram(SymbolKind.FUNCTION, tok)
        return FunctionDecl(name, params, ret, body, line=tok.line, column=tok.column)

    def _parse_method(self) -> MethodDecl:
        tok = self._expect(TokenType.METHOD, "Expected 'method'")
        name, params, ret, body = self._parse_subprogram(SymbolKind.METHOD, tok)
        return MethodDecl(name, params, ret, body, line=tok.line, column=tok.column)

    def _parse_subprogram(self, kind: SymbolKind, start_tok: Token) -> tuple[str, tuple[Parameter, ...], TypeSpec, BlockStmt]:
        name_tok = self._expect(TokenType.IDENTIFIER, f"Expected {kind.value} name")
        self._expect(TokenType.LPAREN, f"Expected '(' after {kind.value} name")
        params = self._parse_params()
        self._expect(TokenType.RPAREN, "Expected ')' after parameters")
        self._expect(TokenType.COLON, "Expected ':' before return type")
        ret_type = self._parse_type_spec()

        self._add_subprogram_symbol(name_tok.lexeme, params, ret_type, kind, start_tok)
        entered = self._enter_scope(name_tok.lexeme)
        try:
            for p in params:
                self._safe_add_symbol(
                    p.name, p.type_spec.to_string(),
                    kind=SymbolKind.PARAMETER, initialized=True, line=p.line, column=p.column,
                )
            body = self._parse_block(open_scope=False)
        finally:
            self._exit_scope(entered)

        return name_tok.lexeme, params, ret_type, body

    def _parse_params(self) -> tuple[Parameter, ...]:
        if self._check(TokenType.RPAREN):
            return ()
        params: list[Parameter] = []
        while True:
            p_type = self._parse_type_spec()
            if p_type.name == "Void":
                raise self._error("Subprogram parameter cannot have type 'Void'")
            p_name = self._expect(TokenType.IDENTIFIER, "Expected parameter name")
            params.append(Parameter(p_name.lexeme, p_type, line=p_type.line, column=p_type.column))
            if not self._match(TokenType.COMMA):
                break
        return tuple(params)

    def _parse_type_spec(self) -> TypeSpec:
        tok = self._current()
        if tok.type in (TokenType.ARRAY, TokenType.STACK):
            self._advance()
            # Inside <...>, '>' closes the container type rather than acting as greater-than.
            self._expect(TokenType.LT, f"Expected '<' after '{tok.lexeme}'")
            elem = self._parse_type_spec()
            self._expect(TokenType.GT, f"Expected '>' after '{tok.lexeme}' element type")
            return TypeSpec(tok.lexeme, elem, line=tok.line, column=tok.column)
        if tok.type in (TokenType.INTEGER, TokenType.FLOAT, TokenType.STRING, TokenType.VOID, TokenType.IDENTIFIER):
            self._advance()
            return TypeSpec(tok.lexeme, line=tok.line, column=tok.column)
        raise self._error("Expected type specifier", tok)

    def _parse_var_decl(self) -> VarDecl:
        type_spec = self._parse_type_spec()
        name_tok = self._expect(TokenType.IDENTIFIER, "Expected variable name")
        size_expr: Optional[Expr] = None
        if self._match(TokenType.LBRACKET):
            if type_spec.name != "Array":
                raise self._error("Only 'Array' declarations can specify '[size]'", name_tok)
            size_expr = self._parse_assignment()
            self._expect(TokenType.RBRACKET, "Expected ']' after array size")
        init_expr = self._parse_assignment() if self._match(TokenType.ASSIGN) else None
        return VarDecl(type_spec, name_tok.lexeme, size_expr, init_expr, line=type_spec.line, column=type_spec.column)

    def _parse_statement(self) -> ASTNode:
        if self._check(TokenType.LBRACE):
            return self._parse_block()
        if self._check(TokenType.IF):
            return self._parse_if()
        if self._check(TokenType.DO):
            return self._parse_do_while()
        if self._check(TokenType.WHILE):
            return self._parse_while()
        if self._check(TokenType.FOR):
            return self._parse_for()
        if self._check(TokenType.RETURN):
            return self._parse_return()
        if self._starts_var_decl():
            decl = self._parse_var_decl()
            self._expect(TokenType.SEMICOLON, "Expected ';' after variable declaration")
            self._add_var_symbol(decl)
            return decl

        expr = self._parse_assignment()
        self._expect(TokenType.SEMICOLON, "Expected ';' after expression")
        return ExprStmt(expr, line=expr.line, column=expr.column)

    def _parse_block(self, *, open_scope: bool = True, label: str = "block") -> BlockStmt:
        lbrace = self._expect(TokenType.LBRACE, "Expected '{'")
        entered = self._enter_scope(f"{self.symbol_table.current_scope}#{label}@{lbrace.line}") if open_scope and self.symbol_table else False
        stmts: list[ASTNode] = []
        try:
            while not self._check(TokenType.RBRACE) and not self._at_end():
                prev = self.pos
                try:
                    stmts.append(self._parse_statement())
                except _SyncPanic:
                    if self._recover(prev, stop_on_top_level=True):
                        break
            self._expect(TokenType.RBRACE, "Expected '}'")
        finally:
            self._exit_scope(entered)
        return BlockStmt(tuple(stmts), line=lbrace.line, column=lbrace.column)

    def _parse_branch(self, label: str) -> Statement:
        if self._check(TokenType.LBRACE):
            return self._parse_block(open_scope=True, label=label)
        stmt = self._parse_statement()
        return stmt if isinstance(stmt, Statement) else BlockStmt((stmt,), line=stmt.line, column=stmt.column)

    def _parse_if(self) -> IfStmt:
        tok = self._expect(TokenType.IF, "Expected 'if'")
        self._expect(TokenType.LPAREN, "Expected '(' after 'if'")
        cond = self._parse_assignment()
        self._expect(TokenType.RPAREN, "Expected ')' after 'if' condition")
        then_br = self._parse_branch("if")
        # Recursive descent binds 'else' to the nearest inner 'if'.
        else_br = self._parse_branch("else") if self._match(TokenType.ELSE) else None
        return IfStmt(cond, then_br, else_br, line=tok.line, column=tok.column)

    def _parse_do_while(self) -> DoWhileStmt:
        tok = self._expect(TokenType.DO, "Expected 'do'")
        body = self._parse_branch("do")
        self._expect(TokenType.WHILE, "Expected 'while' after 'do' body")
        self._expect(TokenType.LPAREN, "Expected '(' after 'while'")
        cond = self._parse_assignment()
        self._expect(TokenType.RPAREN, "Expected ')' after do-while condition")
        self._expect(TokenType.SEMICOLON, "Expected ';' after do-while statement")
        return DoWhileStmt(body, cond, line=tok.line, column=tok.column)

    def _parse_while(self) -> WhileStmt:
        tok = self._expect(TokenType.WHILE, "Expected 'while'")
        self._expect(TokenType.LPAREN, "Expected '(' after 'while'")
        cond = self._parse_assignment()
        self._expect(TokenType.RPAREN, "Expected ')' after while condition")
        return WhileStmt(cond, self._parse_branch("while"), line=tok.line, column=tok.column)

    def _parse_for(self) -> ForStmt:
        tok = self._expect(TokenType.FOR, "Expected 'for'")
        self._expect(TokenType.LPAREN, "Expected '(' after 'for'")
        entered = self._enter_scope(f"{self.symbol_table.current_scope}#for@{tok.line}") if self.symbol_table else False
        try:
            init: Optional[VarDecl | Expr] = None
            if not self._check(TokenType.SEMICOLON):
                if self._starts_var_decl():
                    init = self._parse_var_decl()
                    self._add_var_symbol(init)
                else:
                    init = self._parse_assignment()
            self._expect(TokenType.SEMICOLON, "Expected ';' after 'for' initializer")
            cond = None if self._check(TokenType.SEMICOLON) else self._parse_assignment()
            self._expect(TokenType.SEMICOLON, "Expected ';' after 'for' condition")
            update = None if self._check(TokenType.RPAREN) else self._parse_assignment()
            self._expect(TokenType.RPAREN, "Expected ')' after 'for' clauses")
            body = self._parse_block(open_scope=False) if self._check(TokenType.LBRACE) else self._parse_branch("for")
        finally:
            self._exit_scope(entered)
        return ForStmt(init, cond, update, body, line=tok.line, column=tok.column)

    def _parse_return(self) -> ReturnStmt:
        tok = self._expect(TokenType.RETURN, "Expected 'return'")
        val = None if self._check(TokenType.SEMICOLON) else self._parse_assignment()
        self._expect(TokenType.SEMICOLON, "Expected ';' after return statement")
        return ReturnStmt(val, line=tok.line, column=tok.column)

    # Expressions ordered from lowest to highest precedence (left recursion removed via loops).

    def _parse_assignment(self) -> Expr:
        # Assignment is right-associative (a = b = 1) and only valid on l-values.
        expr = self._parse_equality()
        if eq := self._match(TokenType.ASSIGN):
            if not isinstance(expr, (IdentifierExpr, IndexExpr, MemberExpr)):
                raise self._error("Invalid assignment target", eq)
            return AssignExpr(expr, self._parse_assignment(), line=expr.line, column=expr.column)
        return expr

    def _parse_left_assoc(self, next_rule: Callable[[], Expr], *ops: TokenType) -> Expr:
        # Iterative loop avoids left recursion while keeping operators left-associative.
        expr = next_rule()
        while op := self._match(*ops):
            expr = BinaryExpr(expr, op.lexeme, next_rule(), line=expr.line, column=expr.column)
        return expr

    def _parse_equality(self) -> Expr:
        return self._parse_left_assoc(self._parse_relational, TokenType.EQ)

    def _parse_relational(self) -> Expr:
        return self._parse_left_assoc(self._parse_additive, TokenType.GT)

    def _parse_additive(self) -> Expr:
        return self._parse_left_assoc(self._parse_multiplicative, TokenType.MINUS)

    def _parse_multiplicative(self) -> Expr:
        return self._parse_left_assoc(self._parse_unary, TokenType.MUL, TokenType.DIV)

    def _parse_unary(self) -> Expr:
        if op := self._match(TokenType.MINUS):
            return UnaryExpr(op.lexeme, self._parse_unary(), line=op.line, column=op.column)
        return self._parse_postfix()

    def _parse_postfix(self) -> Expr:
        # Chain calls (), indexing [], and member access . left-to-right.
        expr = self._parse_primary()
        while True:
            if self._match(TokenType.LPAREN):
                args = self._parse_args(TokenType.RPAREN)
                self._expect(TokenType.RPAREN, "Expected ')' after arguments")
                expr = CallExpr(expr, args, line=expr.line, column=expr.column)
            elif self._match(TokenType.LBRACKET):
                idx = self._parse_assignment()
                self._expect(TokenType.RBRACKET, "Expected ']' after index")
                expr = IndexExpr(expr, idx, line=expr.line, column=expr.column)
            elif self._match(TokenType.DOT):
                member = self._expect(TokenType.IDENTIFIER, "Expected member name after '.'")
                expr = MemberExpr(expr, member.lexeme, line=expr.line, column=expr.column)
            else:
                break
        return expr

    def _parse_args(self, closing: TokenType) -> tuple[Expr, ...]:
        if self._check(closing):
            return ()
        args: list[Expr] = []
        while True:
            args.append(self._parse_assignment())
            if not self._match(TokenType.COMMA):
                break
        return tuple(args)

    def _parse_primary(self) -> Expr:
        tok = self._current()
        if self._match(TokenType.INT_LITERAL):
            return LiteralExpr(tok.literal, "Integer", line=tok.line, column=tok.column)
        if self._match(TokenType.FLOAT_LITERAL):
            return LiteralExpr(tok.literal, "Float", line=tok.line, column=tok.column)
        if self._match(TokenType.STRING_LITERAL):
            return LiteralExpr(tok.literal, "String", line=tok.line, column=tok.column)
        if self._match(TokenType.IDENTIFIER):
            return IdentifierExpr(tok.lexeme, line=tok.line, column=tok.column)
        if self._match(TokenType.THIS):
            return ThisExpr(line=tok.line, column=tok.column)
        if self._match(TokenType.SUPER):
            return SuperExpr(line=tok.line, column=tok.column)
        if self._match(TokenType.NEW):
            cls_tok = self._expect(TokenType.IDENTIFIER, "Expected class name after 'new'")
            self._expect(TokenType.LPAREN, "Expected '(' after class name")
            args = self._parse_args(TokenType.RPAREN)
            self._expect(TokenType.RPAREN, "Expected ')' after constructor arguments")
            return NewExpr(cls_tok.lexeme, args, line=tok.line, column=tok.column)
        if self._match(TokenType.LPAREN):
            expr = self._parse_assignment()
            self._expect(TokenType.RPAREN, "Expected ')' after expression")
            return expr
        if self._match(TokenType.LBRACKET):
            elems = self._parse_args(TokenType.RBRACKET)
            self._expect(TokenType.RBRACKET, "Expected ']' after array literal")
            return ArrayLiteral(elems, line=tok.line, column=tok.column)
        raise self._error(f"Unexpected token {tok.lexeme!r}" if tok.lexeme else "Unexpected end of input", tok)


def parse_source(source: str, *, symbol_table: Optional[SymbolTable] = None, raise_on_error: bool = True) -> Program:
    """Lex and parse Zara source code into a Program AST."""
    tokens = Lexer(source).tokenize(raise_on_error=True)
    return Parser(tokens, source=source, symbol_table=symbol_table).parse(raise_on_error=raise_on_error)


def format_ast(node: ASTNode, indent: int = 0) -> str:
    """Format an AST tree as indented text."""
    pad = "  " * indent
    if isinstance(node, TypeSpec):
        return f"{pad}TypeSpec({node.to_string()})"
    if isinstance(node, LiteralExpr):
        return f"{pad}LiteralExpr({node.literal_type}: {node.value!r})"
    if isinstance(node, IdentifierExpr):
        return f"{pad}IdentifierExpr({node.name})"
    if isinstance(node, (ThisExpr, SuperExpr)):
        return f"{pad}{type(node).__name__}()"

    lines = [f"{pad}{type(node).__name__}"]
    for f in fields(node):
        if f.name in ("line", "column"):
            continue
        val = getattr(node, f.name)
        if is_dataclass(val) and isinstance(val, ASTNode):
            lines.append(f"{pad}  {f.name}:\n{format_ast(val, indent + 2)}")
        elif isinstance(val, tuple):
            if not val:
                lines.append(f"{pad}  {f.name}: []")
            else:
                items = "\n".join(format_ast(x, indent + 2) if isinstance(x, ASTNode) else f"{pad}    {x!r}" for x in val)
                lines.append(f"{pad}  {f.name}:\n{items}")
        else:
            lines.append(f"{pad}  {f.name}: {val!r}")
    return "\n".join(lines)


def format_errors(errors: list[SyntaxErrorItem] | tuple[SyntaxErrorItem, ...]) -> str:
    """Format syntax errors with source line pointers."""
    parts: list[str] = []
    for err in errors:
        parts.append(f"[Parser] {err}")
        if err.source_line:
            indent = "".join("\t" if ch == "\t" else " " for ch in err.source_line[: max(0, err.column - 1)])
            parts.append(f"  {err.source_line}\n  {indent}^")
    return "\n".join(parts)
