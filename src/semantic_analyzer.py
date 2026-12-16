"""Semantic analysis for the Zara compiler (Week 5).

The analyzer walks the AST produced by either parser, builds a lexically scoped
type environment, and validates declarations, expressions, subprograms,
classes, arrays, and stacks.  It collects every error it can instead of
stopping at the first one so a single pass can report multiple problems.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Optional

from src.parser import (
    ArrayLiteral,
    AssignExpr,
    ASTNode,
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
    Program,
    ReturnStmt,
    SuperExpr,
    ThisExpr,
    TypeSpec,
    UnaryExpr,
    VarDecl,
    WhileStmt,
    parse_source,
)
from src.symbol_table import SymbolKind


# ---------------------------------------------------------------------------
# Semantic types
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SemanticType:
    """A resolved Zara type such as ``Integer`` or ``Array<Stack<String>>``."""

    name: str
    element: Optional["SemanticType"] = None

    def display(self) -> str:
        if self.element is not None:
            return f"{self.name}<{self.element.display()}>"
        return self.name

    @property
    def is_numeric(self) -> bool:
        return self.name in ("Integer", "Float")

    @property
    def is_error(self) -> bool:
        return self.name == "Error"


INTEGER = SemanticType("Integer")
FLOAT = SemanticType("Float")
STRING = SemanticType("String")
VOID = SemanticType("Void")
BOOLEAN = SemanticType("Boolean")
ERROR = SemanticType("Error")

_STACK_METHODS = ("push", "pop", "peek", "isEmpty")


def _container(name: str, element: SemanticType) -> SemanticType:
    return SemanticType(name, element)


# ---------------------------------------------------------------------------
# Errors and result model
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SemanticErrorItem:
    """Details for a single semantic error found while analyzing."""

    message: str
    line: int
    column: int
    lexeme: str = ""
    source_line: str = ""

    def __str__(self) -> str:
        return f"line {self.line}, col {self.column}: {self.message}"


class SemanticError(Exception):
    """Raised when semantic analysis encounters one or more errors."""

    def __init__(self, errors: Iterable[SemanticErrorItem]) -> None:
        self.errors = tuple(errors)
        summary = "; ".join(str(err) for err in self.errors)
        super().__init__(f"Semantic error(s): {summary}")


@dataclass(frozen=True)
class SemanticSymbol:
    """A declaration recorded by the semantic analyzer."""

    name: str
    kind: SymbolKind
    data_type: SemanticType
    scope: str
    scope_level: int
    line: int = 0
    column: int = 0
    parameters: tuple[tuple[str, SemanticType], ...] = ()
    return_type: Optional[SemanticType] = None

    def type_display(self) -> str:
        if self.kind in (SymbolKind.FUNCTION, SymbolKind.METHOD):
            params = ", ".join(t.display() for _, t in self.parameters)
            ret = self.return_type or self.data_type
            return f"({params}) -> {ret.display()}"
        return self.data_type.display()


@dataclass(frozen=True)
class ClassSummary:
    """Read-only view of a class for reporting."""

    name: str
    superclass: Optional[str]
    fields: tuple[SemanticSymbol, ...]
    methods: tuple[SemanticSymbol, ...]
    line: int = 0
    column: int = 0


@dataclass(frozen=True)
class SemanticAnalysisResult:
    """Outcome of a semantic analysis pass."""

    program: Program
    symbols: tuple[SemanticSymbol, ...]
    classes: tuple[ClassSummary, ...]
    errors: tuple[SemanticErrorItem, ...]

    @property
    def ok(self) -> bool:
        return not self.errors

    def format_table(self) -> str:
        headers = ("Name", "Kind", "Type", "Scope", "Depth", "Line")
        rows = [
            (
                sym.name,
                sym.kind.value,
                sym.type_display(),
                sym.scope,
                str(sym.scope_level),
                str(sym.line) if sym.line else "-",
            )
            for sym in self.symbols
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

    def format_classes(self) -> str:
        lines: list[str] = []
        for cls in self.classes:
            header = cls.name + (f" extends {cls.superclass}" if cls.superclass else "")
            fields = ", ".join(f"{f.name}: {f.data_type.display()}" for f in cls.fields) or "-"
            methods = ", ".join(f"{m.name}{m.type_display()}" for m in cls.methods) or "-"
            lines.append(f"{header}  [fields: {fields}]  [methods: {methods}]")
        return "\n".join(lines)


def format_errors(errors: Iterable[SemanticErrorItem]) -> str:
    """Format semantic errors with source line pointers."""
    parts: list[str] = []
    for err in errors:
        parts.append(f"[Semantic] {err}")
        if err.source_line:
            indent = "".join(
                "\t" if ch == "\t" else " " for ch in err.source_line[: max(0, err.column - 1)]
            )
            parts.append(f"  {err.source_line}\n  {indent}^")
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Internal scope and class models
# ---------------------------------------------------------------------------


class _Scope:
    """One lexical scope in the semantic environment."""

    __slots__ = ("name", "kind", "level", "parent", "symbols")

    def __init__(self, name: str, kind: str, parent: Optional["_Scope"]) -> None:
        self.name = name
        self.kind = kind
        self.parent = parent
        self.level = 0 if parent is None else parent.level + 1
        self.symbols: dict[str, SemanticSymbol] = {}


@dataclass
class _ClassInfo:
    name: str
    superclass: Optional[str]
    scope: _Scope
    node: ClassDecl
    line: int = 0
    column: int = 0
    fields: dict[str, SemanticSymbol] = field(default_factory=dict)
    methods: dict[str, SemanticSymbol] = field(default_factory=dict)

    def summary(self) -> ClassSummary:
        return ClassSummary(
            name=self.name,
            superclass=self.superclass,
            fields=tuple(self.fields.values()),
            methods=tuple(self.methods.values()),
            line=self.line,
            column=self.column,
        )


# ---------------------------------------------------------------------------
# Analyzer
# ---------------------------------------------------------------------------


class SemanticAnalyzer:
    """Validate Zara programs and build a typed, scoped symbol environment."""

    def __init__(
        self,
        program: Program,
        *,
        source: str = "",
        raise_on_error: bool = True,
    ) -> None:
        self.program = program
        self._lines = source.splitlines() if source else []
        self.raise_on_error = raise_on_error

        self.errors: list[SemanticErrorItem] = []
        self.global_scope = _Scope("global", "global", None)
        self.current_scope = self.global_scope
        self.current_class: Optional[_ClassInfo] = None
        self.current_callable: Optional[SemanticSymbol] = None

        self.classes: dict[str, _ClassInfo] = {}
        self._all_symbols: list[SemanticSymbol] = []
        self._var_symbols: dict[int, SemanticSymbol] = {}
        self._callable_symbols: dict[int, SemanticSymbol] = {}

    # -- public API ---------------------------------------------------------

    def analyze(self) -> SemanticAnalysisResult:
        self._run()
        result = SemanticAnalysisResult(
            program=self.program,
            symbols=tuple(self._all_symbols),
            classes=tuple(info.summary() for info in self.classes.values()),
            errors=tuple(self.errors),
        )
        if self.raise_on_error and self.errors:
            raise SemanticError(self.errors)
        return result

    # -- error helpers ------------------------------------------------------

    def _error(self, message: str, node: Any, lexeme: str = "") -> None:
        line = int(getattr(node, "line", 0) or 0)
        column = int(getattr(node, "column", 0) or 0)
        source_line = self._lines[line - 1] if 1 <= line <= len(self._lines) else ""
        self.errors.append(
            SemanticErrorItem(
                message=message,
                line=line,
                column=column,
                lexeme=lexeme,
                source_line=source_line,
            )
        )

    # -- scope helpers ------------------------------------------------------

    def _define(self, scope: _Scope, symbol: SemanticSymbol) -> SemanticSymbol:
        if symbol.name in scope.symbols:
            self._error(
                f"Symbol '{symbol.name}' is already declared in scope '{scope.name}'",
                symbol,
                symbol.name,
            )
            return scope.symbols[symbol.name]
        scope.symbols[symbol.name] = symbol
        self._all_symbols.append(symbol)
        return symbol

    def _lookup(self, name: str, scope: Optional[_Scope] = None) -> Optional[SemanticSymbol]:
        current = scope or self.current_scope
        while current is not None:
            if name in current.symbols:
                return current.symbols[name]
            if current.kind == "class":
                class_name = current.name[len("class:"):]
                info = self.classes.get(class_name)
                if info is not None and info.superclass:
                    inherited = self._resolve_field(info.superclass, name)
                    if inherited is None:
                        inherited = self._resolve_method(info.superclass, name)
                    if inherited is not None:
                        return inherited
            current = current.parent
        return None

    def _push_scope(self, name: str, kind: str) -> _Scope:
        scope = _Scope(name, kind, self.current_scope)
        self.current_scope = scope
        return scope

    def _pop_scope(self) -> None:
        if self.current_scope.parent is not None:
            self.current_scope = self.current_scope.parent

    # -- type helpers -------------------------------------------------------

    def _resolve_type_spec(self, spec: TypeSpec) -> SemanticType:
        name = spec.name
        if name in ("Array", "Stack"):
            if spec.element_type is None:
                self._error(f"'{name}' requires an element type", spec, name)
                return ERROR
            element = self._resolve_type_spec(spec.element_type)
            if element.name == "Void":
                self._error(f"'{name}' element type cannot be 'Void'", spec.element_type, "Void")
                return ERROR
            return _container(name, element)
        if name in ("Integer", "Float", "String", "Void"):
            return SemanticType(name)
        if name in self.classes:
            return SemanticType(name)
        self._error(f"Unknown type '{name}'", spec, name)
        return ERROR

    def _is_assignable(self, target: SemanticType, source: SemanticType) -> bool:
        if target.is_error or source.is_error:
            return True
        if target == source:
            return True
        if target.name == "Float" and source.name == "Integer":
            return True
        if target.name in ("Array", "Stack") and source.name == target.name:
            if target.element is None or source.element is None:
                return False
            return self._is_assignable(target.element, source.element)
        if target.name in self.classes and source.name in self.classes:
            return self._is_subclass(source.name, target.name)
        return False

    def _is_subclass(self, candidate: str, base: str) -> bool:
        seen: set[str] = set()
        current: Optional[str] = candidate
        while current and current not in seen:
            if current == base:
                return True
            seen.add(current)
            info = self.classes.get(current)
            current = info.superclass if info is not None else None
        return False

    def _class_chain(self, name: str) -> Iterable[_ClassInfo]:
        seen: set[str] = set()
        current: Optional[str] = name
        while current and current not in seen:
            seen.add(current)
            info = self.classes.get(current)
            if info is None:
                return
            yield info
            current = info.superclass

    def _resolve_field(self, class_name: str, member: str) -> Optional[SemanticSymbol]:
        for info in self._class_chain(class_name):
            symbol = info.fields.get(member)
            if symbol is not None:
                return symbol
        return None

    def _resolve_method(self, class_name: str, member: str) -> Optional[SemanticSymbol]:
        for info in self._class_chain(class_name):
            symbol = info.methods.get(member)
            if symbol is not None:
                return symbol
        return None

    # -- declaration passes -------------------------------------------------

    def _declare_class(self, node: ClassDecl) -> Optional[_ClassInfo]:
        if node.name in self.classes or node.name in self.global_scope.symbols:
            self._error(f"Class '{node.name}' is already declared", node, node.name)
            return None
        scope = _Scope(f"class:{node.name}", "class", self.global_scope)
        info = _ClassInfo(
            name=node.name,
            superclass=node.superclass,
            scope=scope,
            node=node,
            line=node.line,
            column=node.column,
        )
        self.classes[node.name] = info
        class_symbol = SemanticSymbol(
            name=node.name,
            kind=SymbolKind.CLASS,
            data_type=SemanticType("Class"),
            scope="global",
            scope_level=0,
            line=node.line,
            column=node.column,
        )
        self.global_scope.symbols[node.name] = class_symbol
        self._all_symbols.append(class_symbol)
        return info

    def _collect_class_members(self, node: ClassDecl, info: _ClassInfo) -> None:
        previous = self.current_scope
        self.current_scope = info.scope
        try:
            for member in node.members:
                if isinstance(member, VarDecl):
                    symbol = self._declare_variable(info.scope, member)
                    if symbol is not None and member.name not in info.fields:
                        info.fields[member.name] = symbol
                elif isinstance(member, MethodDecl):
                    symbol = self._declare_callable(info.scope, member, SymbolKind.METHOD)
                    if symbol is not None and member.name not in info.methods:
                        info.methods[member.name] = symbol
        finally:
            self.current_scope = previous

    def _declare_variable(self, scope: _Scope, node: VarDecl) -> SemanticSymbol:
        data_type = self._resolve_type_spec(node.type_spec)
        if data_type.name == "Void":
            self._error(f"Variable '{node.name}' cannot have type 'Void'", node, node.name)
            data_type = ERROR
        kind = SymbolKind.VARIABLE
        symbol = SemanticSymbol(
            name=node.name,
            kind=kind,
            data_type=data_type,
            scope=scope.name,
            scope_level=scope.level,
            line=node.line,
            column=node.column,
        )
        self._var_symbols[id(node)] = symbol
        self._define(scope, symbol)
        return symbol

    def _declare_callable(
        self,
        scope: _Scope,
        node: FunctionDecl | MethodDecl,
        kind: SymbolKind,
    ) -> SemanticSymbol:
        parameters: list[tuple[str, SemanticType]] = []
        seen: set[str] = set()
        for param in node.parameters:
            param_type = self._resolve_type_spec(param.type_spec)
            if param_type.name == "Void":
                self._error(
                    f"Parameter '{param.name}' cannot have type 'Void'", param, param.name
                )
                param_type = ERROR
            if param.name in seen:
                self._error(
                    f"Duplicate parameter '{param.name}' in '{node.name}'", param, param.name
                )
            seen.add(param.name)
            parameters.append((param.name, param_type))

        return_type = self._resolve_type_spec(node.return_type)
        symbol = SemanticSymbol(
            name=node.name,
            kind=kind,
            data_type=return_type,
            scope=scope.name,
            scope_level=scope.level,
            line=node.line,
            column=node.column,
            parameters=tuple(parameters),
            return_type=return_type,
        )
        self._callable_symbols[id(node)] = symbol
        self._define(scope, symbol)
        return symbol

    def _resolve_inheritance(self) -> None:
        for info in self.classes.values():
            if info.superclass and info.superclass not in self.classes:
                self._error(
                    f"Unknown superclass '{info.superclass}' for class '{info.name}'",
                    info.node,
                    info.superclass,
                )
                info.superclass = None

        for name in list(self.classes):
            seen: list[str] = []
            current: Optional[str] = name
            while current:
                if current in seen:
                    self._error(
                        f"Inheritance cycle detected involving class '{name}'",
                        self.classes[name].node,
                        name,
                    )
                    self.classes[current].superclass = None
                    break
                seen.append(current)
                info = self.classes.get(current)
                current = info.superclass if info is not None else None

    # -- pass orchestration -------------------------------------------------

    def _run(self) -> None:
        # Pass 1a: register every class name so types can reference each other.
        for item in self.program.body:
            if isinstance(item, ClassDecl):
                self._declare_class(item)

        # Pass 1b: collect fields and method signatures now that class names exist.
        for item in self.program.body:
            if isinstance(item, ClassDecl):
                info = self.classes.get(item.name)
                if info is not None and info.node is item:
                    self._collect_class_members(item, info)

        self._resolve_inheritance()

        # Pass 1c: top-level signatures first, then global variables.
        for item in self.program.body:
            if isinstance(item, FunctionDecl):
                self._declare_callable(self.global_scope, item, SymbolKind.FUNCTION)
        for item in self.program.body:
            if isinstance(item, VarDecl):
                self._declare_variable(self.global_scope, item)

        # Pass 2: check bodies, initializers, and top-level statements.
        for item in self.program.body:
            if isinstance(item, ClassDecl):
                info = self.classes.get(item.name)
                if info is not None and info.node is item:
                    self._check_class(item, info)
            elif isinstance(item, FunctionDecl):
                self._check_function(item, SymbolKind.FUNCTION)
            elif isinstance(item, VarDecl):
                symbol = self._var_symbols.get(id(item))
                if symbol is not None:
                    self._check_var_decl(item, symbol)
            else:
                self._check_stmt(item)

    # -- statement checking -------------------------------------------------

    def _check_class(self, node: ClassDecl, info: _ClassInfo) -> None:
        previous_scope = self.current_scope
        previous_class = self.current_class
        self.current_scope = info.scope
        self.current_class = info
        try:
            for member in node.members:
                if isinstance(member, VarDecl):
                    symbol = self._var_symbols.get(id(member))
                    if symbol is not None:
                        self._check_var_decl(member, symbol)
                elif isinstance(member, MethodDecl):
                    self._check_function(
                        member, SymbolKind.METHOD, parent=info.scope, class_info=info
                    )
        finally:
            self.current_scope = previous_scope
            self.current_class = previous_class

    def _check_function(
        self,
        node: FunctionDecl | MethodDecl,
        kind: SymbolKind,
        *,
        parent: Optional[_Scope] = None,
        class_info: Optional[_ClassInfo] = None,
    ) -> None:
        symbol = self._callable_symbols.get(id(node))
        if symbol is None:
            return

        parent_scope = parent or self.global_scope
        kind_label = "method" if kind == SymbolKind.METHOD else "function"
        scope = _Scope(node.name, kind_label, parent_scope)
        previous_scope = self.current_scope
        previous_callable = self.current_callable
        previous_class = self.current_class
        self.current_scope = scope
        self.current_callable = symbol
        if class_info is not None:
            self.current_class = class_info
        try:
            for param_node, (param_name, param_type) in zip(node.parameters, symbol.parameters):
                if param_name in scope.symbols:
                    continue
                self._define(
                    scope,
                    SemanticSymbol(
                        name=param_name,
                        kind=SymbolKind.PARAMETER,
                        data_type=param_type,
                        scope=scope.name,
                        scope_level=scope.level,
                        line=param_node.line,
                        column=param_node.column,
                    ),
                )

            for stmt in node.body.statements:
                self._check_stmt(stmt)

            return_type = symbol.return_type or VOID
            if return_type.name not in ("Void", "Error") and not self._guarantees_return(node.body):
                self._error(
                    f"Function '{node.name}' may not return a value on all paths",
                    node,
                    node.name,
                )
        finally:
            self.current_scope = previous_scope
            self.current_callable = previous_callable
            self.current_class = previous_class

    def _check_var_decl(self, node: VarDecl, symbol: SemanticSymbol) -> None:
        if node.array_size is not None:
            size_type = self._type_of(node.array_size)
            if size_type.name not in ("Integer", "Error"):
                self._error(
                    f"Array size must be Integer, got {size_type.display()}",
                    node.array_size,
                )
            if isinstance(node.array_size, LiteralExpr) and isinstance(node.array_size.value, int):
                if node.array_size.value < 0:
                    self._error("Array size cannot be negative", node.array_size)

        if node.initializer is not None:
            init_type = self._type_of(node.initializer)
            if not self._is_assignable(symbol.data_type, init_type):
                self._error(
                    f"Cannot initialize '{node.name}' of type {symbol.data_type.display()} "
                    f"with {init_type.display()}",
                    node.initializer,
                    node.name,
                )

    def _check_stmt(self, node: ASTNode) -> None:
        if isinstance(node, BlockStmt):
            self._push_scope(f"{self.current_scope.name}#block@{node.line}", "block")
            try:
                for stmt in node.statements:
                    self._check_stmt(stmt)
            finally:
                self._pop_scope()
            return

        if isinstance(node, VarDecl):
            symbol = self._declare_variable(self.current_scope, node)
            self._check_var_decl(node, symbol)
            return

        if isinstance(node, IfStmt):
            self._check_condition(node.condition)
            self._check_stmt(node.then_branch)
            if node.else_branch is not None:
                self._check_stmt(node.else_branch)
            return

        if isinstance(node, DoWhileStmt):
            self._check_stmt(node.body)
            self._check_condition(node.condition)
            return

        if isinstance(node, WhileStmt):
            self._check_condition(node.condition)
            self._check_stmt(node.body)
            return

        if isinstance(node, ForStmt):
            self._push_scope(f"{self.current_scope.name}#for@{node.line}", "for")
            try:
                if isinstance(node.init, VarDecl):
                    symbol = self._declare_variable(self.current_scope, node.init)
                    self._check_var_decl(node.init, symbol)
                elif isinstance(node.init, Expr):
                    self._type_of(node.init)
                if node.condition is not None:
                    self._check_condition(node.condition)
                if node.update is not None:
                    self._type_of(node.update)
                if isinstance(node.body, BlockStmt):
                    for stmt in node.body.statements:
                        self._check_stmt(stmt)
                else:
                    self._check_stmt(node.body)
            finally:
                self._pop_scope()
            return

        if isinstance(node, ReturnStmt):
            self._check_return(node)
            return

        if isinstance(node, ExprStmt):
            self._type_of(node.expression)

    def _check_return(self, node: ReturnStmt) -> None:
        if self.current_callable is None:
            self._error("Return statement outside a function or method", node)
            if node.value is not None:
                self._type_of(node.value)
            return

        return_type = self.current_callable.return_type or VOID
        if node.value is None:
            if return_type.name not in ("Void", "Error"):
                self._error(
                    f"Function '{self.current_callable.name}' must return a value of type "
                    f"{return_type.display()}",
                    node,
                    self.current_callable.name,
                )
            return

        value_type = self._type_of(node.value)
        if return_type.name == "Void":
            self._error(
                f"Void function '{self.current_callable.name}' cannot return a value",
                node,
                self.current_callable.name,
            )
        elif not self._is_assignable(return_type, value_type):
            self._error(
                f"Function '{self.current_callable.name}' returns {return_type.display()}, "
                f"got {value_type.display()}",
                node.value,
                self.current_callable.name,
            )

    def _guarantees_return(self, node: ASTNode) -> bool:
        if isinstance(node, ReturnStmt):
            return True
        if isinstance(node, BlockStmt):
            return any(self._guarantees_return(stmt) for stmt in node.statements)
        if isinstance(node, IfStmt):
            return (
                node.else_branch is not None
                and self._guarantees_return(node.then_branch)
                and self._guarantees_return(node.else_branch)
            )
        return False

    def _check_condition(self, expr: Expr) -> None:
        type_ = self._type_of(expr)
        if type_.name not in ("Boolean", "Error"):
            self._error(f"Condition must be Boolean, got {type_.display()}", expr)

    # -- expression typing --------------------------------------------------

    def _type_of(self, expr: Expr) -> SemanticType:
        if isinstance(expr, LiteralExpr):
            return SemanticType(expr.literal_type)

        if isinstance(expr, IdentifierExpr):
            symbol = self._lookup(expr.name)
            if symbol is None:
                if expr.name in self.classes:
                    self._error(
                        f"Class name '{expr.name}' cannot be used as a value", expr, expr.name
                    )
                else:
                    self._error(f"Undeclared identifier '{expr.name}'", expr, expr.name)
                return ERROR
            if symbol.kind == SymbolKind.CLASS:
                self._error(f"Class name '{expr.name}' cannot be used as a value", expr, expr.name)
                return ERROR
            if symbol.kind in (SymbolKind.FUNCTION, SymbolKind.METHOD):
                self._error(
                    f"Function or method '{expr.name}' must be called with '()'",
                    expr,
                    expr.name,
                )
                return ERROR
            return symbol.data_type

        if isinstance(expr, ThisExpr):
            if self.current_class is None:
                self._error("'this' can only be used inside a class method or field", expr)
                return ERROR
            return SemanticType(self.current_class.name)

        if isinstance(expr, SuperExpr):
            if self.current_class is None or not self.current_class.superclass:
                self._error("'super' requires a method in a subclass", expr)
                return ERROR
            return SemanticType(self.current_class.superclass)

        if isinstance(expr, ArrayLiteral):
            return self._type_of_array_literal(expr)

        if isinstance(expr, UnaryExpr):
            operand_type = self._type_of(expr.operand)
            if operand_type.is_error:
                return ERROR
            if not operand_type.is_numeric:
                self._error(
                    f"Operator '{expr.operator}' requires a numeric operand, "
                    f"got {operand_type.display()}",
                    expr,
                )
                return ERROR
            return operand_type

        if isinstance(expr, BinaryExpr):
            return self._check_binary(expr)

        if isinstance(expr, AssignExpr):
            target_type = self._lvalue_type(expr.target)
            value_type = self._type_of(expr.value)
            if not self._is_assignable(target_type, value_type):
                self._error(
                    f"Cannot assign {value_type.display()} to {target_type.display()}", expr
                )
            return target_type

        if isinstance(expr, CallExpr):
            return self._check_call(expr)

        if isinstance(expr, IndexExpr):
            target_type = self._type_of(expr.target)
            index_type = self._type_of(expr.index)
            if index_type.name not in ("Integer", "Error"):
                self._error(
                    f"Array index must be Integer, got {index_type.display()}", expr.index
                )
            if target_type.is_error:
                return ERROR
            if target_type.name != "Array":
                self._error(f"Type '{target_type.display()}' is not indexable", expr.target)
                return ERROR
            return target_type.element or ERROR

        if isinstance(expr, MemberExpr):
            return self._member_type(expr)

        if isinstance(expr, NewExpr):
            if expr.class_name not in self.classes:
                self._error(f"Unknown class '{expr.class_name}'", expr, expr.class_name)
                for arg in expr.arguments:
                    self._type_of(arg)
                return ERROR
            for arg in expr.arguments:
                self._type_of(arg)
            return SemanticType(expr.class_name)

        self._error("Unsupported expression", expr)
        return ERROR

    def _type_of_array_literal(self, expr: ArrayLiteral) -> SemanticType:
        if not expr.elements:
            return _container("Array", ERROR)

        element_type: Optional[SemanticType] = None
        for element in expr.elements:
            current = self._type_of(element)
            if current.is_error:
                continue
            if element_type is None:
                element_type = current
            elif element_type == current:
                continue
            elif element_type.is_numeric and current.is_numeric:
                element_type = FLOAT if "Float" in (element_type.name, current.name) else INTEGER
            else:
                self._error(
                    "Array literal elements have inconsistent types "
                    f"({element_type.display()} and {current.display()})",
                    element,
                )
                return _container("Array", ERROR)

        return _container("Array", element_type or ERROR)

    def _check_binary(self, expr: BinaryExpr) -> SemanticType:
        left = self._type_of(expr.left)
        right = self._type_of(expr.right)
        operator = expr.operator

        if operator in ("-", "*", "/"):
            if left.is_error or right.is_error:
                return ERROR
            if not left.is_numeric:
                self._error(
                    f"Operator '{operator}' requires numeric operands, got {left.display()}",
                    expr.left,
                )
                return ERROR
            if not right.is_numeric:
                self._error(
                    f"Operator '{operator}' requires numeric operands, got {right.display()}",
                    expr.right,
                )
                return ERROR
            return FLOAT if "Float" in (left.name, right.name) else INTEGER

        if operator == ">":
            if left.is_error or right.is_error:
                return BOOLEAN
            if not left.is_numeric or not right.is_numeric:
                self._error(
                    f"Operator '>' requires numeric operands, got {left.display()} and "
                    f"{right.display()}",
                    expr,
                )
            return BOOLEAN

        if operator == "==":
            if left.is_error or right.is_error:
                return BOOLEAN
            if left.name == right.name and left.name in ("Boolean", "String"):
                return BOOLEAN
            if left.is_numeric and right.is_numeric:
                return BOOLEAN
            if left.name in self.classes and right.name in self.classes:
                if self._is_subclass(left.name, right.name) or self._is_subclass(
                    right.name, left.name
                ):
                    return BOOLEAN
            self._error(f"Cannot compare {left.display()} and {right.display()}", expr)
            return BOOLEAN

        self._error(f"Unknown binary operator '{operator}'", expr)
        return ERROR

    def _member_type(self, expr: MemberExpr) -> SemanticType:
        object_type = self._type_of(expr.object_expr)
        if object_type.is_error:
            return ERROR

        if object_type.name in self.classes:
            field_symbol = self._resolve_field(object_type.name, expr.member)
            if field_symbol is not None:
                return field_symbol.data_type
            method_symbol = self._resolve_method(object_type.name, expr.member)
            if method_symbol is not None:
                self._error(
                    f"Method '{expr.member}' must be called with '()'", expr, expr.member
                )
                return ERROR
            self._error(
                f"Class '{object_type.name}' has no member '{expr.member}'", expr, expr.member
            )
            return ERROR

        if object_type.name == "Stack":
            if expr.member in _STACK_METHODS:
                self._error(
                    f"Stack method '{expr.member}' must be called with '()'", expr, expr.member
                )
            else:
                self._error(f"Stack has no member '{expr.member}'", expr, expr.member)
            return ERROR

        if object_type.name == "Array":
            self._error(f"Array has no member '{expr.member}'", expr, expr.member)
            return ERROR

        self._error(f"Type '{object_type.display()}' has no members", expr, expr.member)
        return ERROR

    def _lvalue_type(self, expr: Expr) -> SemanticType:
        if isinstance(expr, IdentifierExpr):
            symbol = self._lookup(expr.name)
            if symbol is None:
                if expr.name in self.classes:
                    self._error(
                        f"Cannot assign to class '{expr.name}'", expr, expr.name
                    )
                else:
                    self._error(f"Undeclared identifier '{expr.name}'", expr, expr.name)
                return ERROR
            if symbol.kind in (SymbolKind.VARIABLE, SymbolKind.PARAMETER):
                return symbol.data_type
            if symbol.kind in (SymbolKind.FUNCTION, SymbolKind.METHOD):
                self._error(
                    f"Cannot assign to function or method '{expr.name}'", expr, expr.name
                )
                return ERROR
            self._error(f"Cannot assign to '{expr.name}'", expr, expr.name)
            return ERROR

        if isinstance(expr, IndexExpr):
            target_type = self._type_of(expr.target)
            index_type = self._type_of(expr.index)
            if index_type.name not in ("Integer", "Error"):
                self._error(
                    f"Array index must be Integer, got {index_type.display()}", expr.index
                )
            if target_type.is_error:
                return ERROR
            if target_type.name != "Array":
                self._error(f"Type '{target_type.display()}' is not indexable", expr.target)
                return ERROR
            return target_type.element or ERROR

        if isinstance(expr, MemberExpr):
            object_type = self._type_of(expr.object_expr)
            if object_type.is_error:
                return ERROR
            if object_type.name in self.classes:
                field_symbol = self._resolve_field(object_type.name, expr.member)
                if field_symbol is not None:
                    return field_symbol.data_type
                method_symbol = self._resolve_method(object_type.name, expr.member)
                if method_symbol is not None:
                    self._error(
                        f"Cannot assign to method '{expr.member}'", expr, expr.member
                    )
                    return ERROR
                self._error(
                    f"Class '{object_type.name}' has no field '{expr.member}'",
                    expr,
                    expr.member,
                )
                return ERROR
            self._error(
                f"Type '{object_type.display()}' has no assignable members", expr, expr.member
            )
            return ERROR

        self._error("Invalid assignment target", expr)
        return ERROR

    # -- calls --------------------------------------------------------------

    def _check_call(self, expr: CallExpr) -> SemanticType:
        callee = expr.callee

        if isinstance(callee, IdentifierExpr):
            symbol = self._lookup(callee.name)
            if symbol is None:
                if callee.name in self.classes:
                    self._error(
                        f"Class '{callee.name}' is not callable", callee, callee.name
                    )
                else:
                    self._error(
                        f"Undeclared function or method '{callee.name}'", callee, callee.name
                    )
                for arg in expr.arguments:
                    self._type_of(arg)
                return ERROR
            if symbol.kind == SymbolKind.CLASS:
                self._error(f"Class '{callee.name}' is not callable", callee, callee.name)
                for arg in expr.arguments:
                    self._type_of(arg)
                return ERROR
            if symbol.kind in (SymbolKind.FUNCTION, SymbolKind.METHOD):
                return self._validate_call(symbol, expr.arguments, callee)
            self._error(f"'{callee.name}' is not callable", callee, callee.name)
            for arg in expr.arguments:
                self._type_of(arg)
            return ERROR

        if isinstance(callee, MemberExpr):
            object_type = self._type_of(callee.object_expr)
            if object_type.is_error:
                for arg in expr.arguments:
                    self._type_of(arg)
                return ERROR
            if object_type.name == "Stack":
                return self._check_stack_method(object_type, callee.member, expr.arguments, callee)
            if object_type.name == "Array":
                for arg in expr.arguments:
                    self._type_of(arg)
                self._error(
                    f"Array has no method '{callee.member}'", callee, callee.member
                )
                return ERROR
            if object_type.name in self.classes:
                method_symbol = self._resolve_method(object_type.name, callee.member)
                if method_symbol is None:
                    self._error(
                        f"Class '{object_type.name}' has no method '{callee.member}'",
                        callee,
                        callee.member,
                    )
                    for arg in expr.arguments:
                        self._type_of(arg)
                    return ERROR
                return self._validate_call(method_symbol, expr.arguments, callee)
            for arg in expr.arguments:
                self._type_of(arg)
            self._error(
                f"Type '{object_type.display()}' has no methods", callee, callee.member
            )
            return ERROR

        self._error("Expression is not callable", expr)
        for arg in expr.arguments:
            self._type_of(arg)
        return ERROR

    def _validate_call(
        self,
        symbol: SemanticSymbol,
        arguments: tuple[Expr, ...],
        site: ASTNode,
    ) -> SemanticType:
        parameters = symbol.parameters
        if len(arguments) != len(parameters):
            self._error(
                f"{symbol.kind.value.title()} '{symbol.name}' expects {len(parameters)} "
                f"argument(s), got {len(arguments)}",
                site,
                symbol.name,
            )

        for index, argument in enumerate(arguments):
            argument_type = self._type_of(argument)
            if index >= len(parameters):
                continue
            expected = parameters[index][1]
            if not self._is_assignable(expected, argument_type):
                self._error(
                    f"Argument {index + 1} of '{symbol.name}' expects {expected.display()}, "
                    f"got {argument_type.display()}",
                    argument,
                )

        return symbol.return_type or ERROR

    def _check_stack_method(
        self,
        stack_type: SemanticType,
        method: str,
        arguments: tuple[Expr, ...],
        site: ASTNode,
    ) -> SemanticType:
        element_type = stack_type.element or ERROR

        if method == "push":
            if len(arguments) != 1:
                self._error(
                    f"Stack.push expects 1 argument, got {len(arguments)}", site, method
                )
            for argument in arguments:
                argument_type = self._type_of(argument)
                if not self._is_assignable(element_type, argument_type):
                    self._error(
                        f"Stack<{element_type.display()}>.push cannot accept "
                        f"{argument_type.display()}",
                        argument,
                    )
            return VOID

        if method in ("pop", "peek"):
            if arguments:
                self._error(f"Stack.{method} expects no arguments", site, method)
                for argument in arguments:
                    self._type_of(argument)
            return element_type

        if method == "isEmpty":
            if arguments:
                self._error("Stack.isEmpty expects no arguments", site, method)
                for argument in arguments:
                    self._type_of(argument)
            return BOOLEAN

        for argument in arguments:
            self._type_of(argument)
        self._error(f"Stack has no method '{method}'", site, method)
        return ERROR


# ---------------------------------------------------------------------------
# Convenience helpers
# ---------------------------------------------------------------------------


def analyze_program(
    program: Program,
    *,
    source: str = "",
    raise_on_error: bool = True,
) -> SemanticAnalysisResult:
    """Run semantic analysis over an already parsed program."""
    return SemanticAnalyzer(program, source=source, raise_on_error=raise_on_error).analyze()


def analyze_source(
    source: str,
    *,
    raise_on_error: bool = True,
) -> SemanticAnalysisResult:
    """Parse and semantically analyze Zara source text."""
    program = parse_source(source)
    return analyze_program(program, source=source, raise_on_error=raise_on_error)
