"""Scoped symbol table for the Zara compiler."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import re
from typing import Any, Iterable, Optional


class SymbolTableError(Exception):
    """Base error for symbol table operations."""


class DuplicateSymbolError(SymbolTableError):
    """Raised on redeclaring a name in the same scope."""


class SymbolNotFoundError(SymbolTableError):
    """Raised when a symbol lookup or update misses."""


class InvalidTypeError(SymbolTableError):
    """Raised when an unknown or invalid Zara type is used."""


class ScopeError(SymbolTableError):
    """Raised on an invalid scope push/pop operation."""


class DataType(str, Enum):
    INTEGER = "Integer"
    FLOAT = "Float"
    STRING = "String"
    ARRAY = "Array"
    STACK = "Stack"
    VOID = "Void"


class SymbolKind(str, Enum):
    VARIABLE = "variable"
    PARAMETER = "parameter"
    FUNCTION = "function"
    METHOD = "method"
    CLASS = "class"


_CONTAINER_TYPE_RE = re.compile(r"^(Array|Stack)\s*<\s*([A-Za-z_][A-Za-z0-9_]*)\s*>$")
_ALL_TYPE_MAP = {dt.value: dt for dt in DataType}
_UNSET = object()


def _coerce_element_type(element_type: str | DataType) -> DataType:
    """Validate an Array or Stack element type."""
    if isinstance(element_type, DataType):
        dt = element_type
    else:
        raw = element_type.strip()
        if raw not in _ALL_TYPE_MAP:
            raise InvalidTypeError(f"Unsupported Zara element type '{element_type}'.")
        dt = _ALL_TYPE_MAP[raw]

    if dt == DataType.VOID:
        raise InvalidTypeError("Array and Stack element types cannot be 'Void'.")
    return dt


def parse_type_spec(
    type_spec: str | DataType,
    element_type: Optional[str | DataType] = None,
) -> tuple[DataType, Optional[DataType]]:
    """Parse a Zara type string like 'Integer' or 'Array<Integer>'."""
    if isinstance(type_spec, DataType):
        base_type = type_spec
        parsed_element = _coerce_element_type(element_type) if element_type is not None else None
    else:
        raw = type_spec.strip()
        match = _CONTAINER_TYPE_RE.match(raw)
        if match:
            base_type = _ALL_TYPE_MAP[match.group(1)]
            inferred_element = _coerce_element_type(match.group(2))
            if element_type is not None:
                explicit_element = _coerce_element_type(element_type)
                if explicit_element != inferred_element:
                    raise InvalidTypeError(
                        f"Conflicting element types: '{inferred_element.value}' vs '{explicit_element.value}'."
                    )
            parsed_element = inferred_element
        elif raw in _ALL_TYPE_MAP:
            base_type = _ALL_TYPE_MAP[raw]
            parsed_element = _coerce_element_type(element_type) if element_type is not None else None
        else:
            raise InvalidTypeError(f"Unsupported Zara data type '{type_spec}'.")

    if parsed_element is not None and base_type not in (DataType.ARRAY, DataType.STACK):
        raise InvalidTypeError(
            f"Type '{base_type.value}' does not accept an element type parameter."
        )

    return base_type, parsed_element


def _normalize_parameters(parameters: Iterable[tuple[str, str]]) -> tuple[tuple[str, str], ...]:
    """Validate and normalize (name, type) pairs for subprogram parameters."""
    parsed_params: list[tuple[str, str]] = []
    for p_name, p_type in parameters:
        if not p_name or not p_name.strip():
            raise SymbolTableError("Parameter name must not be empty.")
        p_base, p_elem = parse_type_spec(p_type)
        if p_base == DataType.VOID:
            raise InvalidTypeError("Subprogram parameters cannot have type 'Void'.")
        normalized_type = f"{p_base.value}<{p_elem.value}>" if p_elem is not None else p_base.value
        parsed_params.append((p_name.strip(), normalized_type))
    return tuple(parsed_params)


def _parse_return_type(
    return_type: str | DataType,
    element_type: Optional[str | DataType] = None,
) -> tuple[DataType, Optional[DataType]]:
    """Parse a subprogram return type, keeping explicit element_type when not inline."""
    ret_str = return_type.value if isinstance(return_type, DataType) else return_type.strip()
    ret_elem = element_type if element_type is not None and "<" not in ret_str else None
    return parse_type_spec(return_type, element_type=ret_elem)


@dataclass
class SymbolEntry:
    """Single entry stored in the symbol table."""

    name: str
    kind: SymbolKind
    data_type: DataType
    scope: str
    scope_level: int
    element_type: Optional[DataType] = None
    size: Optional[int] = None
    parameters: tuple[tuple[str, str], ...] = ()
    return_type: Optional[DataType] = None
    value: Any = None
    initialized: bool = False
    line: Optional[int] = None
    column: Optional[int] = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def type_display(self) -> str:
        """Format the symbol's type or function signature for printing."""
        if self.kind in (SymbolKind.FUNCTION, SymbolKind.METHOD):
            params = ", ".join(p_type for _, p_type in self.parameters)
            ret_base = self.return_type or self.data_type
            ret = (
                f"{ret_base.value}<{self.element_type.value}>"
                if self.element_type is not None
                else ret_base.value
            )
            return f"({params}) -> {ret}"

        base = self.data_type.value
        if self.element_type is not None:
            base = f"{base}<{self.element_type.value}>"
        if self.data_type == DataType.ARRAY and self.size is not None:
            base = f"{base}[{self.size}]"
        return base


@dataclass
class _ScopeFrame:
    name: str
    level: int
    symbols: dict[str, SymbolEntry] = field(default_factory=dict)


class SymbolTable:
    """Lexically scoped symbol table supporting Zara's five data types and subprograms."""

    def __init__(self) -> None:
        self._active_scopes: list[_ScopeFrame] = [_ScopeFrame(name="global", level=0)]
        # Keep exited frames so callers can still inspect function/block tables after a pass finishes.
        self._all_scopes: list[_ScopeFrame] = [self._active_scopes[0]]

    @property
    def current_scope(self) -> str:
        return self._active_scopes[-1].name

    @property
    def current_scope_level(self) -> int:
        return self._active_scopes[-1].level

    def enter_scope(self, scope_name: str) -> int:
        """Open a nested scope and return its depth."""
        clean_name = scope_name.strip()
        if not clean_name:
            raise ScopeError("Scope name must not be empty.")
        frame = _ScopeFrame(name=clean_name, level=len(self._active_scopes))
        self._active_scopes.append(frame)
        self._all_scopes.append(frame)
        return frame.level

    def exit_scope(self) -> str:
        """Close the current inner scope and return its name."""
        if len(self._active_scopes) <= 1:
            raise ScopeError("Cannot exit the global scope.")
        return self._active_scopes.pop().name

    def add(
        self,
        name: str,
        data_type: str | DataType,
        kind: SymbolKind | str = SymbolKind.VARIABLE,
        *,
        element_type: Optional[str | DataType] = None,
        size: Optional[int] = None,
        parameters: Iterable[tuple[str, str]] = (),
        return_type: Optional[str | DataType] = None,
        value: Any = None,
        initialized: Optional[bool] = None,
        line: Optional[int] = None,
        column: Optional[int] = None,
        scope: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
    ) -> SymbolEntry:
        """Add a symbol to the current (or given) active scope."""
        if not name or not name.strip():
            raise SymbolTableError("Symbol name must not be empty.")

        sym_kind = SymbolKind(kind) if isinstance(kind, str) else kind
        base_type, parsed_elem = parse_type_spec(data_type, element_type=element_type)

        if base_type == DataType.VOID and sym_kind not in (SymbolKind.FUNCTION, SymbolKind.METHOD):
            raise InvalidTypeError(f"Only functions or methods may have type 'Void', not '{sym_kind.value}'.")

        if size is not None:
            if base_type != DataType.ARRAY:
                raise InvalidTypeError(f"Size is only valid for Array symbols, not '{base_type.value}'.")
            if size < 0:
                raise InvalidTypeError(f"Array size cannot be negative (got {size}).")

        resolved_return: Optional[DataType] = None
        if sym_kind in (SymbolKind.FUNCTION, SymbolKind.METHOD):
            if return_type is not None:
                resolved_return, parsed_elem = _parse_return_type(return_type, element_type)
            else:
                resolved_return = base_type
            base_type = resolved_return

        target_frame = self._resolve_target_scope(scope)
        if name in target_frame.symbols:
            raise DuplicateSymbolError(
                f"Symbol '{name}' is already declared in scope '{target_frame.name}'."
            )

        parsed_params = _normalize_parameters(parameters)

        entry = SymbolEntry(
            name=name,
            kind=sym_kind,
            data_type=base_type,
            scope=target_frame.name,
            scope_level=target_frame.level,
            element_type=parsed_elem,
            size=size,
            parameters=parsed_params,
            return_type=resolved_return,
            value=value,
            initialized=initialized if initialized is not None else (value is not None),
            line=line,
            column=column,
            metadata=dict(metadata) if metadata else {},
        )
        target_frame.symbols[name] = entry
        return entry

    insert = add

    def update(
        self,
        name: str,
        *,
        data_type: Optional[str | DataType] = None,
        element_type: Optional[str | DataType] = None,
        size: Optional[int] = None,
        value: Any = _UNSET,
        initialized: Optional[bool] = None,
        parameters: Optional[Iterable[tuple[str, str]]] = None,
        return_type: Optional[str | DataType] = None,
        line: Optional[int] = None,
        column: Optional[int] = None,
        metadata: Optional[dict[str, Any]] = None,
        scope: Optional[str] = None,
    ) -> SymbolEntry:
        """Update fields on an existing symbol entry."""
        entry = self.retrieve(name, scope=scope)

        if data_type is not None:
            new_base, new_elem = parse_type_spec(data_type, element_type=element_type)
            if new_base == DataType.VOID and entry.kind not in (SymbolKind.FUNCTION, SymbolKind.METHOD):
                raise InvalidTypeError(
                    f"Only functions or methods may have type 'Void', not '{entry.kind.value}'."
                )
            entry.data_type = new_base
            entry.element_type = new_elem
            if entry.kind in (SymbolKind.FUNCTION, SymbolKind.METHOD) and return_type is None:
                entry.return_type = new_base
        elif element_type is not None and return_type is None:
            if entry.data_type not in (DataType.ARRAY, DataType.STACK):
                raise InvalidTypeError(
                    f"Cannot set element_type on non-container symbol '{name}' of type '{entry.data_type.value}'."
                )
            entry.element_type = _coerce_element_type(element_type)

        if size is not None:
            if entry.data_type != DataType.ARRAY:
                raise InvalidTypeError(f"Size is only valid for Array symbols, not '{entry.data_type.value}'.")
            if size < 0:
                raise InvalidTypeError(f"Array size cannot be negative (got {size}).")
            entry.size = size

        if value is not _UNSET:
            entry.value = value
            if initialized is None:
                entry.initialized = value is not None

        if initialized is not None:
            entry.initialized = initialized

        if parameters is not None:
            entry.parameters = _normalize_parameters(parameters)

        if return_type is not None:
            resolved_ret, resolved_ret_elem = _parse_return_type(return_type, element_type)
            entry.return_type = resolved_ret
            entry.data_type = resolved_ret
            entry.element_type = resolved_ret_elem

        if line is not None:
            entry.line = line
        if column is not None:
            entry.column = column
        if metadata is not None:
            entry.metadata.update(metadata)

        return entry

    def search(
        self,
        name: str,
        *,
        scope: Optional[str] = None,
        current_scope_only: bool = False,
    ) -> bool:
        """Check whether a symbol exists in the given or active scopes."""
        return self.get(name, scope=scope, current_scope_only=current_scope_only) is not None

    def get(
        self,
        name: str,
        *,
        scope: Optional[str] = None,
        current_scope_only: bool = False,
    ) -> Optional[SymbolEntry]:
        """Look up a symbol entry, returning None if not found."""
        if scope is not None:
            for frame in reversed(self._all_scopes):
                if frame.name == scope and name in frame.symbols:
                    return frame.symbols[name]
            return None

        if current_scope_only:
            return self._active_scopes[-1].symbols.get(name)

        for frame in reversed(self._active_scopes):
            if name in frame.symbols:
                return frame.symbols[name]
        return None

    def retrieve(
        self,
        name: str,
        *,
        scope: Optional[str] = None,
        current_scope_only: bool = False,
    ) -> SymbolEntry:
        """Return the matching SymbolEntry or raise SymbolNotFoundError."""
        entry = self.get(name, scope=scope, current_scope_only=current_scope_only)
        if entry is None:
            target = scope or (self.current_scope if current_scope_only else "active scopes")
            raise SymbolNotFoundError(f"Symbol '{name}' not found in {target}.")
        return entry

    def all_symbols(self, include_closed_scopes: bool = True) -> list[SymbolEntry]:
        """Return all stored symbol entries in declaration order."""
        frames = self._all_scopes if include_closed_scopes else self._active_scopes
        entries: list[SymbolEntry] = []
        for frame in frames:
            entries.extend(frame.symbols.values())
        return entries

    def symbols_in_scope(self, scope_name: str) -> list[SymbolEntry]:
        """Return all symbols declared in `scope_name`."""
        entries: list[SymbolEntry] = []
        for frame in self._all_scopes:
            if frame.name == scope_name:
                entries.extend(frame.symbols.values())
        return entries

    def format_table(self, include_closed_scopes: bool = True) -> str:
        """Format the symbol table as a plain-text table."""
        entries = self.all_symbols(include_closed_scopes=include_closed_scopes)
        headers = ("Name", "Kind", "Type", "Scope", "Depth", "Line", "Init", "Value")
        rows = [
            (
                e.name,
                e.kind.value,
                e.type_display,
                e.scope,
                str(e.scope_level),
                str(e.line) if e.line is not None else "-",
                "yes" if e.initialized else "no",
                repr(e.value) if e.value is not None else "-",
            )
            for e in entries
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

    def _resolve_target_scope(self, scope: Optional[str]) -> _ScopeFrame:
        if scope is None:
            return self._active_scopes[-1]
        for frame in reversed(self._active_scopes):
            if frame.name == scope:
                return frame
        raise ScopeError(f"Scope '{scope}' is not currently active.")
