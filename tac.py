from __future__ import annotations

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


class TACGenerator:
    def __init__(self) -> None:
        self.instructions: list[str] = []
        self.temp_counter = 0
        self.label_counter = 0
        self.break_labels: list[str] = []
        self.continue_labels: list[str] = []

    def generate(self, program: Program) -> list[str]:
        self.instructions = []
        self.temp_counter = 0
        self.label_counter = 0
        self.break_labels = []
        self.continue_labels = []

        self.emit(f"{program.name}:")
        self.generate_block(program.body)
        self.emit(f"end {program.name}")
        return list(self.instructions)

    def emit(self, instruction: str) -> None:
        self.instructions.append(instruction)

    def emit_label(self, label: str) -> None:
        self.emit(f"{label}:")

    def new_temp(self) -> str:
        self.temp_counter += 1
        return f"t{self.temp_counter}"

    def new_label(self) -> str:
        self.label_counter += 1
        return f"L{self.label_counter}"

    def generate_block(self, node: Block) -> None:
        for statement in node.statements:
            self.generate_statement(statement)

    def generate_statement(self, node) -> None:
        if isinstance(node, Block):
            self.generate_block(node)
            return

        if isinstance(node, Declaration):
            for declarator in node.declarators:
                self.emit(f"declare {node.var_type} {declarator.name}")
                if declarator.initializer is not None:
                    value = self.generate_expression(declarator.initializer)
                    self.emit(f"{declarator.name} = {value}")
            return

        if isinstance(node, Assignment):
            value = self.generate_expression(node.value)
            self.emit(f"{node.target} = {value}")
            return

        if isinstance(node, ExpressionStatement):
            self.generate_expression(node.expression)
            return

        if isinstance(node, IfStatement):
            else_label = self.new_label()
            end_label = self.new_label() if node.else_branch is not None else None
            condition = self.generate_expression(node.condition)
            self.emit(f"ifFalse {condition} goto {else_label}")
            self.generate_statement(node.then_branch)
            if node.else_branch is None:
                self.emit_label(else_label)
                return

            self.emit(f"goto {end_label}")
            self.emit_label(else_label)
            self.generate_statement(node.else_branch)
            self.emit_label(end_label)
            return

        if isinstance(node, WhileStatement):
            start_label = self.new_label()
            end_label = self.new_label()
            self.emit_label(start_label)
            condition = self.generate_expression(node.condition)
            self.emit(f"ifFalse {condition} goto {end_label}")
            self.break_labels.append(end_label)
            self.continue_labels.append(start_label)
            self.generate_statement(node.body)
            self.continue_labels.pop()
            self.break_labels.pop()
            self.emit(f"goto {start_label}")
            self.emit_label(end_label)
            return

        if isinstance(node, ForStatement):
            if node.initializer is not None:
                self.generate_for_clause(node.initializer)

            start_label = self.new_label()
            update_label = self.new_label()
            end_label = self.new_label()

            self.emit_label(start_label)
            if node.condition is not None:
                condition = self.generate_expression(node.condition)
                self.emit(f"ifFalse {condition} goto {end_label}")

            self.break_labels.append(end_label)
            self.continue_labels.append(update_label)
            self.generate_statement(node.body)
            self.continue_labels.pop()
            self.break_labels.pop()

            self.emit_label(update_label)
            if node.update is not None:
                self.generate_for_clause(node.update)
            self.emit(f"goto {start_label}")
            self.emit_label(end_label)
            return

        if isinstance(node, BreakStatement):
            if self.break_labels:
                self.emit(f"goto {self.break_labels[-1]}")
            return

        if isinstance(node, ContinueStatement):
            if self.continue_labels:
                self.emit(f"goto {self.continue_labels[-1]}")
            return

        if isinstance(node, ReturnStatement):
            if node.value is None:
                self.emit("return")
            else:
                self.emit(f"return {self.generate_expression(node.value)}")
            return

        raise ValueError(f"No TAC generation rule for {type(node).__name__}")

    def generate_for_clause(self, node) -> None:
        if isinstance(node, Declaration):
            self.generate_statement(node)
            return

        if isinstance(node, Assignment):
            self.generate_statement(node)
            return

        self.generate_expression(node)

    def generate_expression(self, node) -> str:
        if isinstance(node, Identifier):
            return node.name

        if isinstance(node, Literal):
            return self.format_literal(node)

        if isinstance(node, UnaryOp):
            operand = self.generate_expression(node.operand)
            temp = self.new_temp()
            self.emit(f"{temp} = {node.operator}{operand}")
            return temp

        if isinstance(node, UpdateExpression):
            variable = node.operand.name
            delta = "1"
            if node.prefix:
                self.emit(f"{variable} = {variable} {node.operator[0]} {delta}")
                return variable

            temp = self.new_temp()
            self.emit(f"{temp} = {variable}")
            self.emit(f"{variable} = {variable} {node.operator[0]} {delta}")
            return temp

        if isinstance(node, BinaryOp):
            left = self.generate_expression(node.left)
            right = self.generate_expression(node.right)
            temp = self.new_temp()
            self.emit(f"{temp} = {left} {node.operator} {right}")
            return temp

        raise ValueError(f"No TAC expression rule for {type(node).__name__}")

    @staticmethod
    def format_literal(node: Literal) -> str:
        if node.value_type == "bool":
            return "true" if node.value else "false"

        if node.value_type == "char":
            return repr(node.value)

        if node.value_type == "string":
            return repr(node.value)

        return str(node.value)
