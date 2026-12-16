"""Syntax-Directed Translation (SDT) for Zara using synthesized attributes."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

from src.lexer import Lexer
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
    Parser,
    Program,
    ReturnStmt,
    SuperExpr,
    ThisExpr,
    UnaryExpr,
    VarDecl,
    WhileStmt,
)
from src.symbol_table import SymbolKind, SymbolTable


class SDTError(Exception):
    """Raised when syntax-directed translation encounters an unsupported AST construct."""


@dataclass(frozen=True)
class SDTAttributes:
    """Synthesized attributes attached to an AST node during SDT."""

    place: str = ""
    code: tuple[str, ...] = ()
    labels: dict[str, str] = field(default_factory=dict)
    data_type: Optional[str] = None
    rule: str = ""


@dataclass(frozen=True)
class TraceStep:
    """Single post-order SDT evaluation record for trace mode."""

    step_no: int
    node_kind: str
    production: str
    action: str
    place: str
    labels: dict[str, str]
    emitted_code: tuple[str, ...]
    line: int
    column: int


@dataclass(frozen=True)
class TranslationResult:
    """Complete output of translating a Zara Program AST."""

    program: Program
    attributes: SDTAttributes
    instructions: tuple[str, ...]
    trace: tuple[TraceStep, ...]
    node_attributes: dict[int, SDTAttributes]
    temp_count: int
    label_count: int


def _format_literal(literal_type: str, value: object) -> str:
    """Format a Zara literal value for intermediate code operands."""
    if literal_type == "String" and isinstance(value, str):
        escaped = value.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return str(value)


def _strip_container_element(type_name: Optional[str]) -> Optional[str]:
    """Extract element type T from 'Array<T>' or 'Stack<T>'."""
    if not type_name or "<" not in type_name or not type_name.endswith(">"):
        return None
    start = type_name.index("<") + 1
    return type_name[start:-1].strip()


class SyntaxDirectedTranslator:
    """Bottom-up attribute evaluator generating intermediate instructions from Zara ASTs."""

    def __init__(self, symbol_table: Optional[SymbolTable] = None) -> None:
        self.symbol_table = symbol_table
        self._temp_counter = 0
        self._label_counter = 0
        self._trace: list[TraceStep] = []
        self._node_attributes: dict[int, SDTAttributes] = {}
        self._scopes: list[dict[str, str]] = [{}]
        self._functions: dict[str, str] = {}
        self._classes: dict[str, tuple[Optional[str], dict[str, str], dict[str, str]]] = {}
        self._current_class: Optional[str] = None

        self._handlers: dict[type[ASTNode], Callable[[ASTNode], SDTAttributes]] = {
            Program: self._visit_program,
            VarDecl: self._visit_var_decl,
            FunctionDecl: self._visit_function_decl,
            MethodDecl: self._visit_method_decl,
            ClassDecl: self._visit_class_decl,
            BlockStmt: self._visit_block_stmt,
            IfStmt: self._visit_if_stmt,
            WhileStmt: self._visit_while_stmt,
            DoWhileStmt: self._visit_do_while_stmt,
            ForStmt: self._visit_for_stmt,
            ReturnStmt: self._visit_return_stmt,
            ExprStmt: self._visit_expr_stmt,
            AssignExpr: self._visit_assign_expr,
            BinaryExpr: self._visit_binary_expr,
            UnaryExpr: self._visit_unary_expr,
            CallExpr: self._visit_call_expr,
            IndexExpr: self._visit_index_expr,
            MemberExpr: self._visit_member_expr,
            NewExpr: self._visit_new_expr,
            ArrayLiteral: self._visit_array_literal,
            IdentifierExpr: self._visit_identifier_expr,
            LiteralExpr: self._visit_literal_expr,
            ThisExpr: self._visit_this_expr,
            SuperExpr: self._visit_super_expr,
        }

    def translate(self, program: Program) -> TranslationResult:
        """Translate a full Program AST and return synthesized attributes, code, and trace."""
        self._reset_state()
        self._seed_from_symbol_table()
        self._preregister_program(program)

        root_attr = self._translate_node(program)
        return TranslationResult(
            program=program,
            attributes=root_attr,
            instructions=root_attr.code,
            trace=tuple(self._trace),
            node_attributes=dict(self._node_attributes),
            temp_count=self._temp_counter,
            label_count=self._label_counter,
        )

    def translate_expr(self, expr: Expr) -> SDTAttributes:
        """Translate a standalone expression AST node and return its synthesized attributes."""
        self._reset_state()
        self._seed_from_symbol_table()
        return self._translate_node(expr)

    def _reset_state(self) -> None:
        self._temp_counter = 0
        self._label_counter = 0
        self._trace = []
        self._node_attributes = {}
        self._scopes = [{}]
        self._functions = {}
        self._classes = {}
        self._current_class = None

    def _seed_from_symbol_table(self) -> None:
        """Seed global symbol types and function signatures from an existing SymbolTable."""
        if self.symbol_table is None:
            return
        for entry in self.symbol_table.all_symbols(include_closed_scopes=True):
            if entry.kind == SymbolKind.FUNCTION:
                self._functions[entry.name] = entry.return_type.value if entry.return_type else entry.data_type.value
                if entry.element_type is not None:
                    self._functions[entry.name] = f"{self._functions[entry.name]}<{entry.element_type.value}>"
            elif entry.scope == "global" and entry.kind == SymbolKind.VARIABLE:
                self._scopes[0][entry.name] = entry.type_display.split("[", 1)[0]

    def _preregister_program(self, program: Program) -> None:
        """Collect top-level subprogram and class signatures before translating bodies."""
        for node in program.body:
            if isinstance(node, FunctionDecl):
                self._functions[node.name] = node.return_type.to_string()
            elif isinstance(node, ClassDecl):
                fields_map: dict[str, str] = {}
                methods_map: dict[str, str] = {}
                for member in node.members:
                    if isinstance(member, VarDecl):
                        fields_map[member.name] = member.type_spec.to_string()
                    elif isinstance(member, MethodDecl):
                        methods_map[member.name] = member.return_type.to_string()
                self._classes[node.name] = (node.superclass, fields_map, methods_map)

    def _new_temp(self) -> str:
        name = f"t{self._temp_counter}"
        self._temp_counter += 1
        return name

    def _new_label(self) -> str:
        name = f"L{self._label_counter}"
        self._label_counter += 1
        return name

    def _push_scope(self) -> None:
        self._scopes.append({})

    def _pop_scope(self) -> None:
        if len(self._scopes) > 1:
            self._scopes.pop()

    def _bind_var(self, name: str, type_str: str) -> None:
        self._scopes[-1][name] = type_str

    def _lookup_type(self, name: str) -> Optional[str]:
        for scope in reversed(self._scopes):
            if name in scope:
                return scope[name]
        if self._current_class:
            inherited = self._lookup_class_member(self._current_class, name, is_method=False)
            if inherited is not None:
                return inherited
        if self.symbol_table is not None:
            entry = self.symbol_table.get(name)
            if entry is not None:
                return entry.type_display.split("[", 1)[0]
        return None

    def _lookup_class_member(self, class_name: Optional[str], member: str, *, is_method: bool) -> Optional[str]:
        visited: set[str] = set()
        curr = class_name
        while curr and curr not in visited and curr in self._classes:
            visited.add(curr)
            superclass, fields_map, methods_map = self._classes[curr]
            table = methods_map if is_method else fields_map
            if member in table:
                return table[member]
            curr = superclass
        return None

    def _record(
        self,
        node: ASTNode,
        attr: SDTAttributes,
        *,
        production: str,
        action: str,
        emitted: tuple[str, ...] = (),
    ) -> SDTAttributes:
        self._node_attributes[id(node)] = attr
        self._trace.append(
            TraceStep(
                step_no=len(self._trace) + 1,
                node_kind=type(node).__name__,
                production=production,
                action=action,
                place=attr.place,
                labels=dict(attr.labels),
                emitted_code=emitted,
                line=node.line,
                column=node.column,
            )
        )
        return attr

    def _translate_node(self, node: ASTNode) -> SDTAttributes:
        handler = self._handlers.get(type(node))
        if handler is None:
            raise SDTError(f"Unsupported AST node '{type(node).__name__}' at line {node.line}, col {node.column}.")
        return handler(node)

    def _visit_program(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, Program)
        chunks: list[str] = []
        for item in node.body:
            item_attr = self._translate_node(item)
            chunks.extend(item_attr.code)
        code = tuple(chunks)
        attr = SDTAttributes(place="", code=code, rule="P -> DeclList")
        return self._record(
            node,
            attr,
            production="P -> DeclList",
            action=f"P.code = concat({len(node.body)} top-level items) [{len(code)} instrs]",
        )

    def _visit_var_decl(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, VarDecl)
        type_str = node.type_spec.to_string()
        self._bind_var(node.name, type_str)
        decl_instr = f"declare {node.name} : {type_str}"

        if node.array_size is not None:
            sz_attr = self._translate_node(node.array_size)
            emitted = (decl_instr, f"{node.name} = alloc_array {sz_attr.place}")
            code = sz_attr.code + emitted
            prod = "D -> Array<T> id [ E ] ;"
            action = f"{node.name}.place = {node.name}; emit alloc_array({sz_attr.place})"
        elif node.initializer is not None:
            init_attr = self._translate_node(node.initializer)
            emitted = (decl_instr, f"{node.name} = {init_attr.place}")
            code = init_attr.code + emitted
            prod = "D -> Type id = E ;"
            action = f"{node.name}.place = {node.name}; emit {node.name} = {init_attr.place}"
        else:
            emitted = (decl_instr,)
            code = emitted
            prod = "D -> Type id ;"
            action = f"{node.name}.place = {node.name}; emit {decl_instr}"

        attr = SDTAttributes(place=node.name, code=code, data_type=type_str, rule=prod)
        return self._record(node, attr, production=prod, action=action, emitted=emitted)

    def _visit_block_stmt(self, node: ASTNode, *, open_scope: bool = True) -> SDTAttributes:
        assert isinstance(node, BlockStmt)
        if open_scope:
            self._push_scope()
        try:
            chunks: list[str] = []
            for stmt in node.statements:
                stmt_attr = self._translate_node(stmt)
                chunks.extend(stmt_attr.code)
        finally:
            if open_scope:
                self._pop_scope()

        code = tuple(chunks)
        prod = "B -> { StmtList }"
        attr = SDTAttributes(place="", code=code, rule=prod)
        return self._record(
            node,
            attr,
            production=prod,
            action=f"B.code = concat({len(node.statements)} statements) [{len(code)} instrs]",
        )

    def _visit_function_decl(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, FunctionDecl)
        return self._translate_subprogram(
            node,
            name=node.name,
            parameters=node.parameters,
            return_type=node.return_type.to_string(),
            body=node.body,
            is_method=False,
        )

    def _visit_method_decl(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, MethodDecl)
        return self._translate_subprogram(
            node,
            name=node.name,
            parameters=node.parameters,
            return_type=node.return_type.to_string(),
            body=node.body,
            is_method=True,
        )

    def _translate_subprogram(
        self,
        node: ASTNode,
        *,
        name: str,
        parameters: tuple,
        return_type: str,
        body: BlockStmt,
        is_method: bool,
    ) -> SDTAttributes:
        if is_method and self._current_class:
            prefix = f"method_{self._current_class}_{name}"
            prod = "M -> method id ( Params ) : Type B"
        elif is_method:
            prefix = f"method_{name}"
            prod = "M -> method id ( Params ) : Type B"
        else:
            prefix = f"func_{name}"
            prod = "D -> function id ( Params ) : Type B"

        entry_label = prefix
        exit_label = f"end_{prefix}"

        self._push_scope()
        param_instrs: list[str] = []
        try:
            for p in parameters:
                p_type = p.type_spec.to_string()
                self._bind_var(p.name, p_type)
                param_instrs.append(f"receive {p.name} : {p_type}")
            body_attr = self._visit_block_stmt(body, open_scope=False)
        finally:
            self._pop_scope()

        body_code = list(body_attr.code)
        if return_type == "Void" and (not body_code or not body_code[-1].startswith("return")):
            body_code.append("return")

        header = (f"{entry_label}:", *param_instrs)
        footer = (f"{exit_label}:",)
        code = header + tuple(body_code) + footer
        labels = {"entry": entry_label, "exit": exit_label}

        attr = SDTAttributes(place=name, code=code, labels=labels, data_type=return_type, rule=prod)
        return self._record(
            node,
            attr,
            production=prod,
            action=f"{name}.labels = {{entry: {entry_label}, exit: {exit_label}}}; params={len(parameters)}",
            emitted=(f"{entry_label}:", *param_instrs, f"{exit_label}:"),
        )

    def _visit_class_decl(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, ClassDecl)
        header = f"class {node.name} extends {node.superclass}" if node.superclass else f"class {node.name}"
        footer = f"end_class {node.name}"

        prev_class = self._current_class
        self._current_class = node.name
        self._push_scope()
        member_code: list[str] = []
        try:
            for member in node.members:
                m_attr = self._translate_node(member)
                member_code.extend(m_attr.code)
        finally:
            self._pop_scope()
            self._current_class = prev_class

        code = (f"{header}:", *member_code, f"{footer}:")
        prod = "C -> class id { Members }"
        attr = SDTAttributes(place=node.name, code=code, data_type=node.name, rule=prod)
        return self._record(
            node,
            attr,
            production=prod,
            action=f"class {node.name} translated ({len(node.members)} members)",
            emitted=(f"{header}:", f"{footer}:"),
        )

    def _visit_if_stmt(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, IfStmt)
        cond_attr = self._translate_node(node.condition)
        then_attr = self._translate_node(node.then_branch)

        if node.else_branch is None:
            l_next = self._new_label()
            emitted = (f"ifFalse {cond_attr.place} goto {l_next}", f"{l_next}:")
            code = cond_attr.code + (f"ifFalse {cond_attr.place} goto {l_next}",) + then_attr.code + (f"{l_next}:",)
            labels = {"next": l_next}
            prod = "S -> if ( E ) S1"
            action = f"S.labels = {{next: {l_next}}}; branch on {cond_attr.place}"
        else:
            l_else = self._new_label()
            l_next = self._new_label()
            else_attr = self._translate_node(node.else_branch)
            emitted = (f"ifFalse {cond_attr.place} goto {l_else}", f"goto {l_next}", f"{l_else}:", f"{l_next}:")
            code = (
                cond_attr.code
                + (f"ifFalse {cond_attr.place} goto {l_else}",)
                + then_attr.code
                + (f"goto {l_next}", f"{l_else}:")
                + else_attr.code
                + (f"{l_next}:",)
            )
            labels = {"false": l_else, "next": l_next}
            prod = "S -> if ( E ) S1 else S2"
            action = f"S.labels = {{false: {l_else}, next: {l_next}}}; branch on {cond_attr.place}"

        attr = SDTAttributes(place="", code=code, labels=labels, rule=prod)
        return self._record(node, attr, production=prod, action=action, emitted=emitted)

    def _visit_while_stmt(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, WhileStmt)
        l_begin = self._new_label()
        l_next = self._new_label()
        cond_attr = self._translate_node(node.condition)
        body_attr = self._translate_node(node.body)

        emitted = (
            f"{l_begin}:",
            f"ifFalse {cond_attr.place} goto {l_next}",
            f"goto {l_begin}",
            f"{l_next}:",
        )
        code = (
            (f"{l_begin}:",)
            + cond_attr.code
            + (f"ifFalse {cond_attr.place} goto {l_next}",)
            + body_attr.code
            + (f"goto {l_begin}", f"{l_next}:")
        )
        labels = {"begin": l_begin, "next": l_next}
        prod = "S -> while ( E ) S1"
        attr = SDTAttributes(place="", code=code, labels=labels, rule=prod)
        return self._record(
            node,
            attr,
            production=prod,
            action=f"S.labels = {{begin: {l_begin}, next: {l_next}}}",
            emitted=emitted,
        )

    def _visit_do_while_stmt(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, DoWhileStmt)
        l_begin = self._new_label()
        l_cond = self._new_label()
        l_next = self._new_label()

        body_attr = self._translate_node(node.body)
        cond_attr = self._translate_node(node.condition)

        emitted = (f"{l_begin}:", f"{l_cond}:", f"if {cond_attr.place} goto {l_begin}", f"{l_next}:")
        code = (
            (f"{l_begin}:",)
            + body_attr.code
            + (f"{l_cond}:",)
            + cond_attr.code
            + (f"if {cond_attr.place} goto {l_begin}", f"{l_next}:")
        )
        labels = {"begin": l_begin, "cond": l_cond, "next": l_next}
        prod = "S -> do S1 while ( E ) ;"
        attr = SDTAttributes(place="", code=code, labels=labels, rule=prod)
        return self._record(
            node,
            attr,
            production=prod,
            action=f"S.labels = {{begin: {l_begin}, cond: {l_cond}, next: {l_next}}}",
            emitted=emitted,
        )

    def _visit_for_stmt(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, ForStmt)
        l_cond = self._new_label()
        l_next = self._new_label()

        self._push_scope()
        try:
            init_code = self._translate_node(node.init).code if node.init is not None else ()
            if node.condition is not None:
                cond_attr = self._translate_node(node.condition)
                cond_code = cond_attr.code + (f"ifFalse {cond_attr.place} goto {l_next}",)
            else:
                cond_code = ()

            if isinstance(node.body, BlockStmt):
                body_attr = self._visit_block_stmt(node.body, open_scope=False)
            else:
                body_attr = self._translate_node(node.body)

            update_code = self._translate_node(node.update).code if node.update is not None else ()
        finally:
            self._pop_scope()

        emitted = (f"{l_cond}:", f"goto {l_cond}", f"{l_next}:")
        if node.condition is not None:
            emitted = (f"{l_cond}:", cond_code[-1], f"goto {l_cond}", f"{l_next}:")

        code = init_code + (f"{l_cond}:",) + cond_code + body_attr.code + update_code + (f"goto {l_cond}", f"{l_next}:")
        labels = {"cond": l_cond, "next": l_next}
        prod = "S -> for ( Init ; E ; Update ) S1"
        attr = SDTAttributes(place="", code=code, labels=labels, rule=prod)
        return self._record(
            node,
            attr,
            production=prod,
            action=f"S.labels = {{cond: {l_cond}, next: {l_next}}}",
            emitted=emitted,
        )

    def _visit_return_stmt(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, ReturnStmt)
        if node.value is None:
            emitted = ("return",)
            attr = SDTAttributes(place="", code=emitted, rule="S -> return ;")
            return self._record(node, attr, production="S -> return ;", action="emit return", emitted=emitted)

        val_attr = self._translate_node(node.value)
        emitted = (f"return {val_attr.place}",)
        code = val_attr.code + emitted
        prod = "S -> return E ;"
        attr = SDTAttributes(place=val_attr.place, code=code, data_type=val_attr.data_type, rule=prod)
        return self._record(
            node,
            attr,
            production=prod,
            action=f"S.place = {val_attr.place}; emit return {val_attr.place}",
            emitted=emitted,
        )

    def _visit_expr_stmt(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, ExprStmt)
        expr_attr = self._translate_node(node.expression)
        prod = "S -> E ;"
        attr = SDTAttributes(place=expr_attr.place, code=expr_attr.code, data_type=expr_attr.data_type, rule=prod)
        return self._record(
            node,
            attr,
            production=prod,
            action=f"S.code = E.code ({len(expr_attr.code)} instrs)",
        )

    def _visit_assign_expr(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, AssignExpr)
        val_attr = self._translate_node(node.value)
        target = node.target

        if isinstance(target, IdentifierExpr):
            target_place = target.name
            target_code: tuple[str, ...] = ()
            prod = "E -> id = E1"
            data_type = self._lookup_type(target.name) or val_attr.data_type
        elif isinstance(target, IndexExpr):
            arr_attr = self._translate_node(target.target)
            idx_attr = self._translate_node(target.index)
            target_place = f"{arr_attr.place}[{idx_attr.place}]"
            target_code = arr_attr.code + idx_attr.code
            prod = "E -> id[E1] = E2"
            data_type = _strip_container_element(arr_attr.data_type) or val_attr.data_type
        elif isinstance(target, MemberExpr):
            obj_attr = self._translate_node(target.object_expr)
            target_place = f"{obj_attr.place}.{target.member}"
            target_code = obj_attr.code
            prod = "E -> E1.id = E2"
            data_type = val_attr.data_type
        else:
            raise SDTError(f"Invalid assignment target '{type(target).__name__}' at line {node.line}.")

        emitted = (f"{target_place} = {val_attr.place}",)
        code = target_code + val_attr.code + emitted
        attr = SDTAttributes(place=target_place, code=code, data_type=data_type, rule=prod)
        return self._record(
            node,
            attr,
            production=prod,
            action=f"E.place = {target_place}; emit {target_place} = {val_attr.place}",
            emitted=emitted,
        )

    def _visit_binary_expr(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, BinaryExpr)
        left_attr = self._translate_node(node.left)
        right_attr = self._translate_node(node.right)
        temp = self._new_temp()
        emitted = (f"{temp} = {left_attr.place} {node.operator} {right_attr.place}",)
        code = left_attr.code + right_attr.code + emitted

        if node.operator in (">", "=="):
            res_type: Optional[str] = "Boolean"
        elif "Float" in (left_attr.data_type, right_attr.data_type):
            res_type = "Float"
        elif left_attr.data_type == "Integer" and right_attr.data_type == "Integer":
            res_type = "Integer"
        else:
            res_type = left_attr.data_type or right_attr.data_type

        prod = f"E -> E1 {node.operator} E2"
        attr = SDTAttributes(place=temp, code=code, data_type=res_type, rule=prod)
        return self._record(
            node,
            attr,
            production=prod,
            action=f"E.place = {temp}; emit {emitted[0]}",
            emitted=emitted,
        )

    def _visit_unary_expr(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, UnaryExpr)
        op_attr = self._translate_node(node.operand)
        temp = self._new_temp()
        emitted = (f"{temp} = {node.operator}{op_attr.place}",)
        code = op_attr.code + emitted
        prod = f"U -> {node.operator} U1"
        attr = SDTAttributes(place=temp, code=code, data_type=op_attr.data_type, rule=prod)
        return self._record(
            node,
            attr,
            production=prod,
            action=f"U.place = {temp}; emit {emitted[0]}",
            emitted=emitted,
        )

    def _visit_call_expr(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, CallExpr)
        arg_attrs = [self._translate_node(arg) for arg in node.arguments]
        arg_eval_code = tuple(instr for a in arg_attrs for instr in a.code)
        param_instrs = tuple(f"param {a.place}" for a in arg_attrs)
        argc = len(arg_attrs)

        if isinstance(node.callee, IdentifierExpr):
            fn_name = node.callee.name
            ret_type = self._functions.get(fn_name)
            if ret_type is None and self._current_class:
                ret_type = self._lookup_class_member(self._current_class, fn_name, is_method=True)
            if ret_type == "Void":
                call_instr = f"call {fn_name}, {argc}"
                place = ""
            else:
                place = self._new_temp()
                call_instr = f"{place} = call {fn_name}, {argc}"
            code = arg_eval_code + param_instrs + (call_instr,)
            prod = "E -> id ( Args )"
            action = (
                f"emit {argc} param(s) and {call_instr}"
                if not place
                else f"E.place = {place}; emit {argc} param(s) and {call_instr}"
            )
            emitted = param_instrs + (call_instr,)
        elif isinstance(node.callee, MemberExpr):
            obj_attr = self._translate_node(node.callee.object_expr)
            method_name = node.callee.member
            ret_type = self._infer_method_return(obj_attr.data_type, method_name)
            if ret_type == "Void":
                call_instr = f"call_method {obj_attr.place}, {method_name}, {argc}"
                place = ""
            else:
                place = self._new_temp()
                call_instr = f"{place} = call_method {obj_attr.place}, {method_name}, {argc}"
            code = obj_attr.code + arg_eval_code + param_instrs + (call_instr,)
            prod = "E -> E1.id ( Args )"
            action = (
                f"emit {argc} param(s) and {call_instr}"
                if not place
                else f"E.place = {place}; emit {argc} param(s) and {call_instr}"
            )
            emitted = param_instrs + (call_instr,)
        else:
            callee_attr = self._translate_node(node.callee)
            place = self._new_temp()
            ret_type = None
            call_instr = f"{place} = call {callee_attr.place}, {argc}"
            code = callee_attr.code + arg_eval_code + param_instrs + (call_instr,)
            prod = "E -> E1 ( Args )"
            action = f"E.place = {place}; emit {call_instr}"
            emitted = param_instrs + (call_instr,)

        attr = SDTAttributes(place=place, code=code, data_type=ret_type, rule=prod)
        return self._record(node, attr, production=prod, action=action, emitted=emitted)

    def _infer_method_return(self, receiver_type: Optional[str], method_name: str) -> Optional[str]:
        if receiver_type and receiver_type.startswith("Stack<"):
            elem_type = _strip_container_element(receiver_type)
            if method_name == "push":
                return "Void"
            if method_name in ("pop", "peek"):
                return elem_type
            if method_name == "isEmpty":
                return "Boolean"
        if receiver_type in self._classes:
            return self._lookup_class_member(receiver_type, method_name, is_method=True)
        return None

    def _visit_index_expr(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, IndexExpr)
        arr_attr = self._translate_node(node.target)
        idx_attr = self._translate_node(node.index)
        temp = self._new_temp()
        emitted = (f"{temp} = {arr_attr.place}[{idx_attr.place}]",)
        code = arr_attr.code + idx_attr.code + emitted
        elem_type = _strip_container_element(arr_attr.data_type)
        prod = "P -> P1 [ E ]"
        attr = SDTAttributes(place=temp, code=code, data_type=elem_type, rule=prod)
        return self._record(
            node,
            attr,
            production=prod,
            action=f"P.place = {temp}; emit {emitted[0]}",
            emitted=emitted,
        )

    def _visit_member_expr(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, MemberExpr)
        obj_attr = self._translate_node(node.object_expr)
        temp = self._new_temp()
        emitted = (f"{temp} = {obj_attr.place}.{node.member}",)
        code = obj_attr.code + emitted
        member_type = self._lookup_class_member(obj_attr.data_type, node.member, is_method=False)
        prod = "P -> P1 . id"
        attr = SDTAttributes(place=temp, code=code, data_type=member_type, rule=prod)
        return self._record(
            node,
            attr,
            production=prod,
            action=f"P.place = {temp}; emit {emitted[0]}",
            emitted=emitted,
        )

    def _visit_new_expr(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, NewExpr)
        arg_attrs = [self._translate_node(arg) for arg in node.arguments]
        arg_eval_code = tuple(instr for a in arg_attrs for instr in a.code)
        param_instrs = tuple(f"param {a.place}" for a in arg_attrs)
        temp = self._new_temp()
        new_instr = f"{temp} = new {node.class_name}, {len(arg_attrs)}"
        code = arg_eval_code + param_instrs + (new_instr,)
        prod = "P -> new id ( Args )"
        attr = SDTAttributes(place=temp, code=code, data_type=node.class_name, rule=prod)
        return self._record(
            node,
            attr,
            production=prod,
            action=f"P.place = {temp}; emit {new_instr}",
            emitted=param_instrs + (new_instr,),
        )

    def _visit_array_literal(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, ArrayLiteral)
        elem_attrs = [self._translate_node(elem) for elem in node.elements]
        eval_code = tuple(instr for e in elem_attrs for instr in e.code)
        temp = self._new_temp()
        alloc_instr = f"{temp} = alloc_array {len(elem_attrs)}"
        store_instrs = tuple(f"{temp}[{idx}] = {e.place}" for idx, e in enumerate(elem_attrs))
        emitted = (alloc_instr, *store_instrs)
        code = eval_code + emitted
        elem_type = elem_attrs[0].data_type if elem_attrs else None
        arr_type = f"Array<{elem_type}>" if elem_type else "Array"
        prod = "P -> [ Args ]"
        attr = SDTAttributes(place=temp, code=code, data_type=arr_type, rule=prod)
        return self._record(
            node,
            attr,
            production=prod,
            action=f"P.place = {temp}; allocate {len(elem_attrs)} element(s)",
            emitted=emitted,
        )

    def _visit_identifier_expr(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, IdentifierExpr)
        dtype = self._lookup_type(node.name)
        prod = "F -> id"
        attr = SDTAttributes(place=node.name, code=(), data_type=dtype, rule=prod)
        return self._record(node, attr, production=prod, action=f"F.place = {node.name}")

    def _visit_literal_expr(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, LiteralExpr)
        place = _format_literal(node.literal_type, node.value)
        prod = f"F -> {node.literal_type.lower()}_literal"
        attr = SDTAttributes(place=place, code=(), data_type=node.literal_type, rule=prod)
        return self._record(node, attr, production=prod, action=f"F.place = {place}")

    def _visit_this_expr(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, ThisExpr)
        dtype = self._current_class
        attr = SDTAttributes(place="this", code=(), data_type=dtype, rule="F -> this")
        return self._record(node, attr, production="F -> this", action="F.place = this")

    def _visit_super_expr(self, node: ASTNode) -> SDTAttributes:
        assert isinstance(node, SuperExpr)
        super_name = self._classes[self._current_class][0] if self._current_class in self._classes else None
        attr = SDTAttributes(place="super", code=(), data_type=super_name, rule="F -> super")
        return self._record(node, attr, production="F -> super", action="F.place = super")


def translate_source(
    source: str,
    *,
    symbol_table: Optional[SymbolTable] = None,
) -> TranslationResult:
    """Lex, parse, and run syntax-directed translation on Zara source code."""
    tokens = Lexer(source).tokenize(raise_on_error=True)
    table = symbol_table if symbol_table is not None else SymbolTable()
    program = Parser(tokens, source=source, symbol_table=table).parse(raise_on_error=True)
    return SyntaxDirectedTranslator(symbol_table=table).translate(program)


def format_instructions(instructions: tuple[str, ...] | list[str]) -> str:
    """Format generated intermediate instructions with unindented labels."""
    lines: list[str] = []
    for instr in instructions:
        if instr.endswith(":"):
            lines.append(instr)
        else:
            lines.append(f"    {instr}")
    return "\n".join(lines)


def format_trace(trace: tuple[TraceStep, ...] | list[TraceStep]) -> str:
    """Format step-by-step SDT attribute evaluation trace for display."""
    if not trace:
        return "(no trace steps recorded)"

    lines: list[str] = []
    for step in trace:
        loc = f"L{step.line}:C{step.column}" if step.line else "-"
        place_str = step.place if step.place else "-"
        labels_str = (
            ", ".join(f"{k}={v}" for k, v in step.labels.items())
            if step.labels
            else "-"
        )
        lines.append(
            f"[{step.step_no:>2}] {loc:<7} {step.node_kind:<14} | {step.production:<34} | "
            f"place={place_str:<12} | labels={labels_str}"
        )
        lines.append(f"     rule: {step.action}")
        if step.emitted_code:
            for instr in step.emitted_code:
                lines.append(f"     emit: {instr}")
    return "\n".join(lines)
