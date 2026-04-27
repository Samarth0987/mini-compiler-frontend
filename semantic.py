from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from ast_nodes import (
    Assignment,
    BinaryOp,
    Block,
    BreakStatement,
    ContinueStatement,
    Declaration,
    ExpressionStatement,
    ForStatement,
    Identifier,
    IfStatement,
    Literal,
    Program,
    ReturnStatement,
    UnaryOp,
    UpdateExpression,
    WhileStatement,
)


NUMERIC_TYPES = {"char", "int", "float", "double"}
SCALAR_TYPES = NUMERIC_TYPES | {"bool"}


@dataclass(eq=False)
class Symbol:
    name: str
    symbol_type: str
    line: int
    scope_level: int
    initialized: bool = False


class SemanticAnalyzer:
    def __init__(self, diagnostics) -> None:
        self.diagnostics = diagnostics
        self.scopes: list[dict[str, Symbol]] = []
        self.loop_depth = 0
        self.current_function: Optional[Program] = None
        self._statement_undeclared: Optional[set[str]] = None
        self._statement_uninitialized: Optional[set[str]] = None
        self._saw_return = False
        self.symbols: list[Symbol] = []

    def analyze(self, program: Program) -> None:
        self.current_function = program
        self._saw_return = False
        self.push_scope()
        self.visit_block(program.body, create_scope=False)
        self.pop_scope()

        if program.return_type != "void" and not self._saw_return:
            self.report(
                f"Semantic error: function '{program.name}' must return a value",
                line=program.line,
            )

    def push_scope(self) -> None:
        self.scopes.append({})

    def pop_scope(self) -> None:
        self.scopes.pop()

    def current_scope(self) -> dict[str, Symbol]:
        return self.scopes[-1]

    def current_scope_level(self) -> int:
        return len(self.scopes) - 1

    def report(self, message: str, *, line=None, severity: str = "error") -> None:
        self.diagnostics.report(
            message,
            phase="semantic",
            severity=severity,
            line=line,
        )

    def visit_statement(self, statement) -> bool:
        previous_undeclared = self._statement_undeclared
        previous_uninitialized = self._statement_uninitialized
        self._statement_undeclared = set()
        self._statement_uninitialized = set()
        try:
            return self.visit(statement)
        finally:
            self._statement_undeclared = previous_undeclared
            self._statement_uninitialized = previous_uninitialized

    def visit(self, node):
        method_name = f"visit_{type(node).__name__.lower()}"
        visitor = getattr(self, method_name, None)
        if visitor is None:
            raise ValueError(f"No semantic visitor for {type(node).__name__}")
        return visitor(node)

    def visit_block(self, node: Block, *, create_scope: bool = True) -> bool:
        if create_scope:
            self.push_scope()

        flow_continues = True
        try:
            for statement in node.statements:
                if not flow_continues:
                    self.report(
                        "Semantic warning: unreachable code",
                        line=statement.line,
                        severity="warning",
                    )
                    continue

                flow_continues = self.visit_statement(statement)
            return flow_continues
        finally:
            if create_scope:
                self.pop_scope()

    def visit_declaration(self, node: Declaration) -> bool:
        scope = self.current_scope()
        for declarator in node.declarators:
            if declarator.name in scope:
                original_line = scope[declarator.name].line
                self.report(
                    (
                        f"Semantic error: variable '{declarator.name}' already declared "
                        f"in this scope (originally at line {original_line})"
                    ),
                    line=declarator.line,
                )
                continue

            symbol = Symbol(
                name=declarator.name,
                symbol_type=node.var_type,
                line=declarator.line,
                scope_level=self.current_scope_level(),
            )
            scope[declarator.name] = symbol
            self.symbols.append(symbol)

            if declarator.initializer is not None:
                initializer_type = self.visit_expression(declarator.initializer)
                symbol.initialized = self._check_assignment_compatibility(
                    target_type=node.var_type,
                    source_type=initializer_type,
                    target_name=declarator.name,
                    line=declarator.line,
                )
        return True

    def visit_assignment(self, node: Assignment) -> bool:
        target_symbol = self.lookup_symbol(
            node.target,
            node.line,
            context="assignment",
        )
        value_type = self.visit_expression(node.value)
        if target_symbol is None:
            return True

        if self._check_assignment_compatibility(
            target_type=target_symbol.symbol_type,
            source_type=value_type,
            target_name=node.target,
            line=node.line,
        ):
            target_symbol.initialized = True
        return True

    def visit_expressionstatement(self, node: ExpressionStatement) -> bool:
        self.visit_expression(node.expression)
        return True

    def visit_ifstatement(self, node: IfStatement) -> bool:
        self._check_condition(node.condition, line=node.line)
        visible_symbols = self._visible_symbols()
        base_state = self._snapshot_initialization(visible_symbols)

        self._restore_initialization(base_state)
        then_falls_through = self.visit_statement(node.then_branch)
        then_state = self._snapshot_initialization(visible_symbols)

        if node.else_branch is None:
            if then_falls_through:
                self._intersect_initialization(base_state, then_state)
            else:
                self._restore_initialization(base_state)
            return True

        self._restore_initialization(base_state)
        else_falls_through = self.visit_statement(node.else_branch)
        else_state = self._snapshot_initialization(visible_symbols)

        if then_falls_through and else_falls_through:
            self._intersect_initialization(then_state, else_state)
        elif then_falls_through:
            self._restore_initialization(then_state)
        elif else_falls_through:
            self._restore_initialization(else_state)
        else:
            self._restore_initialization(base_state)

        return then_falls_through or else_falls_through

    def visit_whilestatement(self, node: WhileStatement) -> bool:
        self._check_condition(node.condition, line=node.line)
        base_state = self._snapshot_initialization()
        self.loop_depth += 1
        try:
            self.visit_statement(node.body)
        finally:
            self.loop_depth -= 1
            self._restore_initialization(base_state)
        return True

    def visit_forstatement(self, node: ForStatement) -> bool:
        self.push_scope()
        try:
            if node.initializer is not None:
                self.visit_for_clause(node.initializer)

            loop_state = self._snapshot_initialization()
            if node.condition is not None:
                self._check_condition(node.condition, line=node.line)

            self.loop_depth += 1
            try:
                self.visit_statement(node.body)
            finally:
                self.loop_depth -= 1

            if node.update is not None:
                self.visit_for_clause(node.update)
            self._restore_initialization(loop_state)
        finally:
            self.pop_scope()
        return True

    def visit_breakstatement(self, node: BreakStatement) -> bool:
        if self.loop_depth == 0:
            self.report("Semantic error: 'break' can only be used inside a loop", line=node.line)
        return False

    def visit_continuestatement(self, node: ContinueStatement) -> bool:
        if self.loop_depth == 0:
            self.report(
                "Semantic error: 'continue' can only be used inside a loop",
                line=node.line,
            )
        return False

    def visit_returnstatement(self, node: ReturnStatement) -> bool:
        self._saw_return = True
        assert self.current_function is not None

        return_type = self.current_function.return_type
        if return_type == "void":
            if node.value is not None:
                self.report(
                    "Semantic error: void function cannot return a value",
                    line=node.line,
                )
            return False

        if node.value is None:
            self.report(
                f"Semantic error: function '{self.current_function.name}' must return a value",
                line=node.line,
            )
            return False

        value_type = self.visit_expression(node.value)
        self._check_assignment_compatibility(
            target_type=return_type,
            source_type=value_type,
            target_name="return value",
            line=node.line,
        )

        if (
            self.current_function.name == "main"
            and isinstance(node.value, Literal)
            and node.value.value_type == "int"
            and node.value.value != 0
        ):
            self.report(
                "Semantic warning: main usually returns 0 on success",
                line=node.line,
                severity="warning",
            )
        return False

    def visit_expression(self, node):
        return self.visit(node)

    def visit_identifier(self, node: Identifier):
        symbol = self.lookup_symbol(node.name, node.line)
        if symbol is None:
            return None

        if not symbol.initialized and self._statement_uninitialized is not None:
            if node.name not in self._statement_uninitialized:
                self.report(
                    f"Semantic warning: variable '{node.name}' may be used before initialization",
                    line=node.line,
                    severity="warning",
                )
                self._statement_uninitialized.add(node.name)

        return symbol.symbol_type

    def visit_literal(self, node: Literal):
        return node.value_type

    def visit_unaryop(self, node: UnaryOp):
        operand_type = self.visit_expression(node.operand)
        if operand_type is None:
            return None

        if operand_type not in NUMERIC_TYPES:
            self.report(
                f"Semantic error: unary operator '{node.operator}' requires a numeric operand",
                line=node.line,
            )
            return None

        return operand_type

    def visit_updateexpression(self, node: UpdateExpression):
        symbol = self.lookup_symbol(node.operand.name, node.line)
        if symbol is None:
            return None

        if not symbol.initialized and self._statement_uninitialized is not None:
            if node.operand.name not in self._statement_uninitialized:
                self.report(
                    f"Semantic warning: variable '{node.operand.name}' may be used before initialization",
                    line=node.line,
                    severity="warning",
                )
                self._statement_uninitialized.add(node.operand.name)

        if symbol.symbol_type not in NUMERIC_TYPES:
            self.report(
                (
                    f"Semantic error: operator '{node.operator}' requires a numeric variable, "
                    f"but '{node.operand.name}' is of type '{symbol.symbol_type}'"
                ),
                line=node.line,
            )
            return None

        return symbol.symbol_type

    def visit_binaryop(self, node: BinaryOp):
        left_type = self.visit_expression(node.left)
        right_type = self.visit_expression(node.right)
        if left_type is None or right_type is None:
            return None

        if node.operator in {"+", "-", "*", "/", "%"}:
            if left_type in NUMERIC_TYPES and right_type in NUMERIC_TYPES:
                return self.promote_numeric_type(left_type, right_type)

            self.report(
                (
                    f"Semantic error: operator '{node.operator}' requires numeric operands, "
                    f"but got '{left_type}' and '{right_type}'"
                ),
                line=node.line,
            )
            return None

        if node.operator in {"==", "!=", ">", "<", ">=", "<="}:
            if self.are_comparable(left_type, right_type):
                return "bool"

            self.report(
                (
                    f"Semantic error: cannot compare values of type "
                    f"'{left_type}' and '{right_type}'"
                ),
                line=node.line,
            )
            return None

        self.report(f"Semantic error: unsupported operator '{node.operator}'", line=node.line)
        return None

    def visit_for_clause(self, node) -> None:
        if isinstance(node, Declaration):
            self.visit_declaration(node)
        elif isinstance(node, Assignment):
            self.visit_assignment(node)
        else:
            self.visit_expression(node)

    def lookup_symbol(self, name: str, line: int, *, context: str = "use"):
        for scope in reversed(self.scopes):
            symbol = scope.get(name)
            if symbol is not None:
                return symbol

        if self._statement_undeclared is not None and name in self._statement_undeclared:
            return None

        if context == "assignment":
            message = f"Semantic error: variable '{name}' not declared before assignment"
        else:
            message = f"Semantic error: use of undeclared variable '{name}'"

        self.report(message, line=line)
        if self._statement_undeclared is not None:
            self._statement_undeclared.add(name)
        return None

    def _check_condition(self, expression, *, line: int) -> None:
        expression_type = self.visit_expression(expression)
        if expression_type is None:
            return

        if expression_type not in SCALAR_TYPES:
            self.report(
                f"Semantic error: condition must be scalar, got '{expression_type}'",
                line=line,
            )

    def _check_assignment_compatibility(
        self,
        *,
        target_type: str,
        source_type: Optional[str],
        target_name: str,
        line: int,
    ) -> bool:
        if source_type is None:
            return False

        if self.is_assignable(target_type, source_type):
            return True

        self.report(
            (
                f"Semantic error: cannot assign value of type '{source_type}' "
                f"to {target_name} of type '{target_type}'"
            ),
            line=line,
        )
        return False

    def _visible_symbols(self) -> list[Symbol]:
        return [symbol for scope in self.scopes for symbol in scope.values()]

    def _snapshot_initialization(self, symbols: Optional[list[Symbol]] = None) -> dict[Symbol, bool]:
        selected_symbols = self._visible_symbols() if symbols is None else symbols
        return {symbol: symbol.initialized for symbol in selected_symbols}

    @staticmethod
    def _restore_initialization(snapshot: dict[Symbol, bool]) -> None:
        for symbol, initialized in snapshot.items():
            symbol.initialized = initialized

    @staticmethod
    def _intersect_initialization(*snapshots: dict[Symbol, bool]) -> None:
        if not snapshots:
            return

        for symbol in snapshots[0]:
            symbol.initialized = all(snapshot[symbol] for snapshot in snapshots)

    @staticmethod
    def are_comparable(left_type: str, right_type: str) -> bool:
        if left_type == right_type:
            return True

        if left_type in NUMERIC_TYPES and right_type in NUMERIC_TYPES:
            return True

        return False

    @staticmethod
    def is_assignable(target_type: str, source_type: str) -> bool:
        if target_type == source_type:
            return True

        if target_type == "double" and source_type in {"float", "int", "char"}:
            return True

        if target_type == "float" and source_type in {"int", "char"}:
            return True

        if target_type == "int" and source_type == "char":
            return True

        return False

    @staticmethod
    def promote_numeric_type(left_type: str, right_type: str) -> str:
        if "double" in {left_type, right_type}:
            return "double"

        if "float" in {left_type, right_type}:
            return "float"

        if "int" in {left_type, right_type}:
            return "int"

        return "char"
