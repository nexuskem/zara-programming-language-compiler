"""Three-Address Code (TAC) generator for Zara ASTs (Week 7)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

from src.lexer import Lexer
from src.parser import (
    ASTNode, ArrayLiteral, AssignExpr, BinaryExpr, BlockStmt, CallExpr, ClassDecl,
    DoWhileStmt, Expr, ExprStmt, ForStmt, FunctionDecl, IdentifierExpr, IfStmt,
    IndexExpr, LiteralExpr, MemberExpr, MethodDecl, NewExpr, Parameter, Parser,
    Program, ReturnStmt, SuperExpr, ThisExpr, UnaryExpr, VarDecl, WhileStmt,
)
from src.semantic_analyzer import SemanticAnalysisResult, SemanticAnalyzer
from src.symbol_table import SymbolKind, SymbolTable
from src.tac_ir import (
    JumpTargetRecord, TACError, TACInstruction, TACOp, TACProgram, TACSubprogram,
    TACVerificationResult, format_quadruples, format_tac, format_verification,
)
from src.tac_verifier import verify_tac

__all__ = [
    "JumpTargetRecord",
    "TACError",
    "TACGenerator",
    "TACInstruction",
    "TACOp",
    "TACProgram",
    "TACSubprogram",
    "TACVerificationResult",
    "format_quadruples",
    "format_tac",
    "format_verification",
    "generate_tac",
    "generate_tac_from_source",
    "verify_tac",
]

_BINARY_OP_MAP = {"*": TACOp.MUL, "/": TACOp.DIV, "-": TACOp.SUB, ">": TACOp.GT, "==": TACOp.EQ}
_STACK_QUERY_OPS = {
    "pop": (TACOp.STACK_POP, None),
    "peek": (TACOp.STACK_PEEK, None),
    "isEmpty": (TACOp.STACK_EMPTY, "Boolean"),
}
_STACK_METHODS = frozenset({"push", *_STACK_QUERY_OPS})


def _format_literal(literal_type: str, value: object) -> str:
    if literal_type == "String" and isinstance(value, str):
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return str(value)


def _strip_container_element(type_name: Optional[str]) -> Optional[str]:
    if not type_name or "<" not in type_name or not type_name.endswith(">"):
        return None
    return type_name[type_name.index("<") + 1 : -1].strip()


@dataclass
class _ScopeBinding:
    tac_name: str
    data_type: str


class TACGenerator:
    """Lowers a Zara AST into verified Three-Address Code (TAC) quadruples."""

    def __init__(
        self,
        symbol_table: Optional[SymbolTable] = None,
        semantic_result: Optional[SemanticAnalysisResult] = None,
    ) -> None:
        self.symbol_table = symbol_table
        self.semantic_result = semantic_result
        self._stmt_handlers: dict[type[ASTNode], Callable[[ASTNode], None]] = {
            VarDecl: self._gen_var_decl,
            FunctionDecl: self._gen_function_decl,
            MethodDecl: self._gen_method_decl,
            ClassDecl: self._gen_class_decl,
            BlockStmt: self._gen_block_stmt,
            IfStmt: self._gen_if_stmt,
            WhileStmt: self._gen_while_stmt,
            DoWhileStmt: self._gen_do_while_stmt,
            ForStmt: self._gen_for_stmt,
            ReturnStmt: self._gen_return_stmt,
            ExprStmt: self._gen_expr_stmt,
        }
        self._expr_handlers: dict[type[ASTNode], Callable[[ASTNode], tuple[str, Optional[str]]]] = {
            AssignExpr: self._gen_assign_expr,
            BinaryExpr: self._gen_binary_expr,
            UnaryExpr: self._gen_unary_expr,
            CallExpr: self._gen_call_expr,
            IndexExpr: self._gen_index_expr,
            MemberExpr: self._gen_member_expr,
            NewExpr: self._gen_new_expr,
            ArrayLiteral: self._gen_array_literal,
            IdentifierExpr: self._gen_identifier_expr,
            LiteralExpr: self._gen_literal_expr,
            ThisExpr: self._gen_this_expr,
            SuperExpr: self._gen_super_expr,
        }
        self._reset_state()

    def generate(self, program: Program, *, verify: bool = True) -> TACProgram:
        """Lower a Zara Program AST into structured TAC and optionally verify it."""
        self._reset_state()
        self._seed_metadata(program)
        for item in program.body:
            self._gen_node(item)

        instructions = tuple(self._instructions)
        verification = verify_tac(instructions)
        if verify and not verification.is_valid:
            raise TACError("TAC verification failed:\n" + "\n".join(verification.errors))

        return TACProgram(
            program=program,
            instructions=instructions,
            subprograms=tuple(self._subprograms),
            temp_count=self._temp_counter,
            label_count=self._label_counter,
            verification=verification,
        )

    def _reset_state(self) -> None:
        self._temp_counter = 0
        self._label_counter = 0
        self._instructions: list[TACInstruction] = []
        self._subprograms: list[TACSubprogram] = []
        self._scopes: list[dict[str, _ScopeBinding]] = [{}]
        self._used_local_names: set[str] = set()
        self._functions: dict[str, str] = {}
        self._classes: dict[str, tuple[Optional[str], dict[str, str], dict[str, str]]] = {}
        self._current_class: Optional[str] = None
        self._in_subprogram = False

    def _seed_metadata(self, program: Program) -> None:
        if self.symbol_table is not None:
            for entry in self.symbol_table.all_symbols(include_closed_scopes=True):
                if entry.kind == SymbolKind.FUNCTION:
                    ret = entry.return_type.value if entry.return_type else entry.data_type.value
                    self._functions[entry.name] = f"{ret}<{entry.element_type.value}>" if entry.element_type else ret
                elif entry.scope == "global" and entry.kind == SymbolKind.VARIABLE:
                    self._scopes[0][entry.name] = _ScopeBinding(entry.name, entry.type_display.split("[", 1)[0])

        if self.semantic_result is not None:
            for sym in self.semantic_result.symbols:
                if sym.kind == SymbolKind.FUNCTION and sym.return_type is not None:
                    self._functions[sym.name] = sym.return_type.display()
                elif sym.scope == "global" and sym.kind == SymbolKind.VARIABLE:
                    self._scopes[0][sym.name] = _ScopeBinding(sym.name, sym.data_type.display())
            for cls in self.semantic_result.classes:
                fields = {f.name: f.data_type.display() for f in cls.fields}
                methods = {m.name: (m.return_type or m.data_type).display() for m in cls.methods}
                self._classes[cls.name] = (cls.superclass, fields, methods)

        for node in program.body:
            if isinstance(node, FunctionDecl):
                self._functions[node.name] = node.return_type.to_string()
            elif isinstance(node, ClassDecl):
                fields = {m.name: m.type_spec.to_string() for m in node.members if isinstance(m, VarDecl)}
                methods = {m.name: m.return_type.to_string() for m in node.members if isinstance(m, MethodDecl)}
                self._classes[node.name] = (node.superclass, fields, methods)

    def _new_temp(self) -> str:
        name = f"t{self._temp_counter}"
        self._temp_counter += 1
        return name

    def _new_label(self) -> str:
        name = f"L{self._label_counter}"
        self._label_counter += 1
        return name

    def _emit(
        self, op: TACOp, arg1: str = "", arg2: str = "", result: str = "",
        *, data_type: Optional[str] = None, node: Optional[ASTNode] = None,
    ) -> None:
        self._instructions.append(
            TACInstruction(
                op, arg1, arg2, result, data_type,
                node.line if node else 0, node.column if node else 0,
            )
        )

    def _bind_var(self, name: str, type_str: str) -> str:
        tac_name = name
        if self._in_subprogram:
            if tac_name in self._used_local_names:
                suffix = 1
                while f"{name}${suffix}" in self._used_local_names:
                    suffix += 1
                tac_name = f"{name}${suffix}"
            self._used_local_names.add(tac_name)
        self._scopes[-1][name] = _ScopeBinding(tac_name, type_str)
        return tac_name

    def _lookup_binding(self, name: str) -> Optional[_ScopeBinding]:
        for scope in reversed(self._scopes):
            if name in scope:
                return scope[name]
        if self._current_class:
            inherited = self._lookup_class_member(self._current_class, name, is_method=False)
            if inherited is not None:
                return _ScopeBinding(name, inherited)
        if self.symbol_table is not None:
            entry = self.symbol_table.get(name)
            if entry is not None:
                return _ScopeBinding(name, entry.type_display.split("[", 1)[0])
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

    def _gen_node(self, node: ASTNode) -> None:
        handler = self._stmt_handlers.get(type(node))
        if handler is None:
            raise TACError(f"Unsupported statement '{type(node).__name__}' at line {node.line}, col {node.column}.")
        handler(node)

    def _gen_expr(self, node: Expr) -> tuple[str, Optional[str]]:
        handler = self._expr_handlers.get(type(node))
        if handler is None:
            raise TACError(f"Unsupported expression '{type(node).__name__}' at line {node.line}, col {node.column}.")
        return handler(node)

    # --- Declarations & subprograms ---

    def _gen_var_decl(self, node: ASTNode) -> None:
        assert isinstance(node, VarDecl)
        type_str = node.type_spec.to_string()
        tac_name = self._bind_var(node.name, type_str)
        self._emit(TACOp.DECLARE, type_str, "", tac_name, data_type=type_str, node=node)
        if self._current_class and not self._in_subprogram:
            return
        if node.array_size is not None:
            sz_place, _ = self._gen_expr(node.array_size)
            self._emit(TACOp.ALLOC_ARRAY, sz_place, "", tac_name, data_type=type_str, node=node)
        elif type_str.startswith("Stack<") and node.initializer is None:
            self._emit(TACOp.ALLOC_STACK, _strip_container_element(type_str) or "", "", tac_name, data_type=type_str, node=node)
        elif node.initializer is not None:
            init_place, _ = self._gen_expr(node.initializer)
            self._emit(TACOp.ASSIGN, init_place, "", tac_name, data_type=type_str, node=node)

    def _gen_function_decl(self, node: ASTNode) -> None:
        assert isinstance(node, FunctionDecl)
        self._gen_subprogram(node, node.name, node.parameters, node.return_type.to_string(), node.body, is_method=False)

    def _gen_method_decl(self, node: ASTNode) -> None:
        assert isinstance(node, MethodDecl)
        self._gen_subprogram(node, node.name, node.parameters, node.return_type.to_string(), node.body, is_method=True)

    def _gen_subprogram(
        self, node: ASTNode, name: str, parameters: tuple[Parameter, ...],
        return_type: str, body: BlockStmt, *, is_method: bool,
    ) -> None:
        prefix = f"method_{self._current_class}_{name}" if (is_method and self._current_class) else (f"method_{name}" if is_method else f"func_{name}")
        entry_label, exit_label = prefix, f"end_{prefix}"
        start_idx = len(self._instructions)
        self._emit(TACOp.FUNC_BEGIN, return_type, "", entry_label, data_type=return_type, node=node)

        prev_in_sub, prev_locals = self._in_subprogram, self._used_local_names
        self._in_subprogram, self._used_local_names = True, set()
        self._scopes.append({})
        param_pairs: list[tuple[str, str]] = []
        try:
            for p in parameters:
                p_type = p.type_spec.to_string()
                tac_p = self._bind_var(p.name, p_type)
                param_pairs.append((tac_p, p_type))
                self._emit(TACOp.RECEIVE, p_type, "", tac_p, data_type=p_type, node=p)
            self._gen_block_stmt(body, open_scope=False)
        finally:
            self._scopes.pop()
            self._in_subprogram, self._used_local_names = prev_in_sub, prev_locals

        if return_type == "Void" and (not self._instructions or self._instructions[-1].op != TACOp.RETURN):
            self._emit(TACOp.RETURN, node=node)
        self._emit(TACOp.FUNC_END, "", "", exit_label, node=node)

        self._subprograms.append(TACSubprogram(
            name=name, kind="method" if is_method else "function", entry_label=entry_label,
            exit_label=exit_label, return_type=return_type, parameters=tuple(param_pairs),
            instructions=tuple(self._instructions[start_idx:]), class_name=self._current_class if is_method else None,
        ))

    def _gen_class_decl(self, node: ASTNode) -> None:
        assert isinstance(node, ClassDecl)
        self._emit(TACOp.CLASS_BEGIN, node.superclass or "", "", node.name, data_type=node.name, node=node)
        prev_class, self._current_class = self._current_class, node.name
        self._scopes.append({})
        try:
            for member in node.members:
                self._gen_node(member)
        finally:
            self._scopes.pop()
            self._current_class = prev_class
        self._emit(TACOp.CLASS_END, "", "", node.name, data_type=node.name, node=node)

    # --- Statements & control flow ---

    def _gen_block_stmt(self, node: ASTNode, *, open_scope: bool = True) -> None:
        assert isinstance(node, BlockStmt)
        if open_scope:
            self._scopes.append({})
        try:
            for stmt in node.statements:
                self._gen_node(stmt)
        finally:
            if open_scope:
                self._scopes.pop()

    def _gen_if_stmt(self, node: ASTNode) -> None:
        assert isinstance(node, IfStmt)
        cond_place, _ = self._gen_expr(node.condition)
        if node.else_branch is None:
            l_next = self._new_label()
            self._emit(TACOp.IF_FALSE, cond_place, "", l_next, node=node)
            self._gen_node(node.then_branch)
            self._emit(TACOp.LABEL, "", "", l_next, node=node)
        else:
            l_else, l_next = self._new_label(), self._new_label()
            self._emit(TACOp.IF_FALSE, cond_place, "", l_else, node=node)
            self._gen_node(node.then_branch)
            self._emit(TACOp.GOTO, "", "", l_next, node=node)
            self._emit(TACOp.LABEL, "", "", l_else, node=node)
            self._gen_node(node.else_branch)
            self._emit(TACOp.LABEL, "", "", l_next, node=node)

    def _gen_while_stmt(self, node: ASTNode) -> None:
        assert isinstance(node, WhileStmt)
        l_begin, l_next = self._new_label(), self._new_label()
        self._emit(TACOp.LABEL, "", "", l_begin, node=node)
        cond_place, _ = self._gen_expr(node.condition)
        self._emit(TACOp.IF_FALSE, cond_place, "", l_next, node=node)
        self._gen_node(node.body)
        self._emit(TACOp.GOTO, "", "", l_begin, node=node)
        self._emit(TACOp.LABEL, "", "", l_next, node=node)

    def _gen_do_while_stmt(self, node: ASTNode) -> None:
        assert isinstance(node, DoWhileStmt)
        l_begin, l_cond = self._new_label(), self._new_label()
        self._emit(TACOp.LABEL, "", "", l_begin, node=node)
        self._gen_node(node.body)
        self._emit(TACOp.LABEL, "", "", l_cond, node=node)
        cond_place, _ = self._gen_expr(node.condition)
        self._emit(TACOp.IF_TRUE, cond_place, "", l_begin, node=node)

    def _gen_for_stmt(self, node: ASTNode) -> None:
        assert isinstance(node, ForStmt)
        l_cond, l_next = self._new_label(), self._new_label()
        self._scopes.append({})
        try:
            if isinstance(node.init, VarDecl):
                self._gen_var_decl(node.init)
            elif node.init is not None:
                self._gen_expr(node.init)
            self._emit(TACOp.LABEL, "", "", l_cond, node=node)
            if node.condition is not None:
                cond_place, _ = self._gen_expr(node.condition)
                self._emit(TACOp.IF_FALSE, cond_place, "", l_next, node=node)
            if isinstance(node.body, BlockStmt):
                self._gen_block_stmt(node.body, open_scope=False)
            else:
                self._gen_node(node.body)
            if node.update is not None:
                self._gen_expr(node.update)
            self._emit(TACOp.GOTO, "", "", l_cond, node=node)
            self._emit(TACOp.LABEL, "", "", l_next, node=node)
        finally:
            self._scopes.pop()

    def _gen_return_stmt(self, node: ASTNode) -> None:
        assert isinstance(node, ReturnStmt)
        if node.value is None:
            self._emit(TACOp.RETURN, node=node)
        else:
            val_place, val_type = self._gen_expr(node.value)
            self._emit(TACOp.RETURN, val_place, data_type=val_type, node=node)

    def _gen_expr_stmt(self, node: ASTNode) -> None:
        assert isinstance(node, ExprStmt)
        self._gen_expr(node.expression)

    # --- Expressions ---

    def _gen_assign_expr(self, node: ASTNode) -> tuple[str, Optional[str]]:
        assert isinstance(node, AssignExpr)
        val_place, val_type = self._gen_expr(node.value)
        target = node.target
        if isinstance(target, IdentifierExpr):
            binding = self._lookup_binding(target.name)
            t_place = binding.tac_name if binding else target.name
            r_type = (binding.data_type if binding else None) or val_type
            self._emit(TACOp.ASSIGN, val_place, "", t_place, data_type=r_type, node=node)
            return t_place, r_type
        if isinstance(target, IndexExpr):
            arr_place, arr_type = self._gen_expr(target.target)
            idx_place, _ = self._gen_expr(target.index)
            elem_type = _strip_container_element(arr_type) or val_type
            self._emit(TACOp.ARRAY_STORE, idx_place, val_place, arr_place, data_type=elem_type, node=node)
            return val_place, elem_type
        if isinstance(target, MemberExpr):
            obj_place, obj_type = self._gen_expr(target.object_expr)
            m_type = self._lookup_class_member(obj_type, target.member, is_method=False) or val_type
            self._emit(TACOp.MEMBER_STORE, target.member, val_place, obj_place, data_type=m_type, node=node)
            return val_place, m_type
        raise TACError(f"Invalid assignment target '{type(target).__name__}' at line {node.line}.")

    def _gen_binary_expr(self, node: ASTNode) -> tuple[str, Optional[str]]:
        assert isinstance(node, BinaryExpr)
        l_place, l_type = self._gen_expr(node.left)
        r_place, r_type = self._gen_expr(node.right)
        tac_op = _BINARY_OP_MAP.get(node.operator)
        if tac_op is None:
            raise TACError(f"Unsupported binary operator '{node.operator}' at line {node.line}.")
        if node.operator in (">", "=="):
            res_type: Optional[str] = "Boolean"
        elif "Float" in (l_type, r_type):
            res_type = "Float"
        else:
            res_type = "Integer" if (l_type == "Integer" and r_type == "Integer") else (l_type or r_type)
        temp = self._new_temp()
        self._emit(tac_op, l_place, r_place, temp, data_type=res_type, node=node)
        return temp, res_type

    def _gen_unary_expr(self, node: ASTNode) -> tuple[str, Optional[str]]:
        assert isinstance(node, UnaryExpr)
        if node.operator != "-":
            raise TACError(f"Unsupported unary operator '{node.operator}' at line {node.line}.")
        op_place, op_type = self._gen_expr(node.operand)
        temp = self._new_temp()
        self._emit(TACOp.NEG, op_place, "", temp, data_type=op_type, node=node)
        return temp, op_type

    def _push_params(self, arg_places: list[tuple[str, Optional[str]]], node: ASTNode) -> None:
        for arg_place, arg_type in arg_places:
            self._emit(TACOp.PARAM, arg_place, data_type=arg_type, node=node)

    def _gen_call_expr(self, node: ASTNode) -> tuple[str, Optional[str]]:
        assert isinstance(node, CallExpr)
        arg_places = [self._gen_expr(arg) for arg in node.arguments]
        if isinstance(node.callee, MemberExpr):
            obj_place, obj_type = self._gen_expr(node.callee.object_expr)
            method = node.callee.member
            if obj_type and obj_type.startswith("Stack<") and method in _STACK_METHODS:
                return self._gen_stack_call(node, obj_place, obj_type, method, arg_places)
            ret_type = self._infer_method_return(obj_type, method)
            op, target = TACOp.CALL_METHOD, f"{obj_place}.{method}"
        elif isinstance(node.callee, IdentifierExpr):
            fn_name = node.callee.name
            method_ret = self._lookup_class_member(self._current_class, fn_name, is_method=True) if self._current_class else None
            if method_ret is not None:
                op, target, ret_type = TACOp.CALL_METHOD, f"this.{fn_name}", method_ret
            else:
                op, target, ret_type = TACOp.CALL, fn_name, self._functions.get(fn_name)
        else:
            callee_place, _ = self._gen_expr(node.callee)
            op, target, ret_type = TACOp.CALL, callee_place, None

        self._push_params(arg_places, node)
        place = "" if ret_type == "Void" else self._new_temp()
        self._emit(op, target, str(len(arg_places)), place, data_type=ret_type, node=node)
        return place, ret_type

    def _gen_stack_call(
        self, node: CallExpr, stack_place: str, stack_type: str,
        method_name: str, arg_places: list[tuple[str, Optional[str]]],
    ) -> tuple[str, Optional[str]]:
        elem_type = _strip_container_element(stack_type)
        if method_name == "push":
            self._emit(TACOp.STACK_PUSH, stack_place, arg_places[0][0] if arg_places else "", data_type="Void", node=node)
            return "", "Void"
        op, fixed_type = _STACK_QUERY_OPS[method_name]
        res_type = fixed_type or elem_type
        temp = self._new_temp()
        self._emit(op, stack_place, "", temp, data_type=res_type, node=node)
        return temp, res_type

    def _infer_method_return(self, receiver_type: Optional[str], method_name: str) -> Optional[str]:
        if receiver_type and receiver_type.startswith("Stack<"):
            if method_name == "push":
                return "Void"
            if method_name in ("pop", "peek"):
                return _strip_container_element(receiver_type)
            if method_name == "isEmpty":
                return "Boolean"
        return self._lookup_class_member(receiver_type, method_name, is_method=True) if receiver_type in self._classes else None

    def _gen_index_expr(self, node: ASTNode) -> tuple[str, Optional[str]]:
        assert isinstance(node, IndexExpr)
        arr_place, arr_type = self._gen_expr(node.target)
        idx_place, _ = self._gen_expr(node.index)
        elem_type = _strip_container_element(arr_type)
        temp = self._new_temp()
        self._emit(TACOp.ARRAY_LOAD, arr_place, idx_place, temp, data_type=elem_type, node=node)
        return temp, elem_type

    def _gen_member_expr(self, node: ASTNode) -> tuple[str, Optional[str]]:
        assert isinstance(node, MemberExpr)
        obj_place, obj_type = self._gen_expr(node.object_expr)
        member_type = self._lookup_class_member(obj_type, node.member, is_method=False)
        temp = self._new_temp()
        self._emit(TACOp.MEMBER_LOAD, obj_place, node.member, temp, data_type=member_type, node=node)
        return temp, member_type

    def _gen_new_expr(self, node: ASTNode) -> tuple[str, Optional[str]]:
        assert isinstance(node, NewExpr)
        arg_places = [self._gen_expr(arg) for arg in node.arguments]
        self._push_params(arg_places, node)
        temp = self._new_temp()
        self._emit(TACOp.NEW_OBJ, node.class_name, str(len(arg_places)), temp, data_type=node.class_name, node=node)
        return temp, node.class_name

    def _gen_array_literal(self, node: ASTNode) -> tuple[str, Optional[str]]:
        assert isinstance(node, ArrayLiteral)
        elem_places = [self._gen_expr(elem) for elem in node.elements]
        elem_type = elem_places[0][1] if elem_places else None
        arr_type = f"Array<{elem_type}>" if elem_type else "Array"
        temp = self._new_temp()
        self._emit(TACOp.ALLOC_ARRAY, str(len(elem_places)), "", temp, data_type=arr_type, node=node)
        for idx, (elem_place, _) in enumerate(elem_places):
            self._emit(TACOp.ARRAY_STORE, str(idx), elem_place, temp, data_type=elem_type, node=node)
        return temp, arr_type

    def _gen_identifier_expr(self, node: ASTNode) -> tuple[str, Optional[str]]:
        assert isinstance(node, IdentifierExpr)
        binding = self._lookup_binding(node.name)
        return (binding.tac_name, binding.data_type) if binding else (node.name, None)

    def _gen_literal_expr(self, node: ASTNode) -> tuple[str, Optional[str]]:
        assert isinstance(node, LiteralExpr)
        return _format_literal(node.literal_type, node.value), node.literal_type

    def _gen_this_expr(self, node: ASTNode) -> tuple[str, Optional[str]]:
        return "this", self._current_class

    def _gen_super_expr(self, node: ASTNode) -> tuple[str, Optional[str]]:
        super_name = self._classes[self._current_class][0] if self._current_class in self._classes else None
        return "super", super_name


def generate_tac(
    program: Program, *, symbol_table: Optional[SymbolTable] = None,
    semantic_result: Optional[SemanticAnalysisResult] = None, verify: bool = True,
) -> TACProgram:
    """Generate and optionally verify TAC for an already-parsed Zara Program AST."""
    return TACGenerator(symbol_table=symbol_table, semantic_result=semantic_result).generate(program, verify=verify)


def generate_tac_from_source(source: str, *, run_semantic_check: bool = True, verify: bool = True) -> TACProgram:
    """Lex, parse, optionally type-check, and generate verified TAC for Zara source."""
    tokens = Lexer(source).tokenize(raise_on_error=True)
    table = SymbolTable()
    program = Parser(tokens, source=source, symbol_table=table).parse(raise_on_error=True)
    sem = SemanticAnalyzer(program, source=source, raise_on_error=True).analyze() if run_semantic_check else None
    return generate_tac(program, symbol_table=table, semantic_result=sem, verify=verify)
