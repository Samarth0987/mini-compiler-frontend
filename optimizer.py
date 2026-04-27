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
    IfStatement,
    Literal,
    Program,
    ReturnStatement,
    UnaryOp,
    UpdateExpression,
    VarDeclarator,
    WhileStatement,
)


NUMERIC_LITERAL_TYPES = {"int", "float"}


class ConstantFolder:
    def fold(self, program: Program) -> Program:
        return Program(
            line=program.line,
            return_type=program.return_type,
            name=program.name,
            body=self.fold_block(program.body),
        )

    def fold_block(self, node: Block) -> Block:
        return Block(
            line=node.line,
            statements=[self.fold_statement(statement) for statement in node.statements],
        )

    def fold_statement(self, node):
        if isinstance(node, Block):
            return self.fold_block(node)

        if isinstance(node, Declaration):
            return Declaration(
                line=node.line,
                var_type=node.var_type,
                declarators=[
                    VarDeclarator(
                        line=declarator.line,
                        name=declarator.name,
                        initializer=(
                            None
                            if declarator.initializer is None
                            else self.fold_expression(declarator.initializer)
                        ),
                    )
                    for declarator in node.declarators
                ],
            )

        if isinstance(node, Assignment):
            return Assignment(
                line=node.line,
                target=node.target,
                value=self.fold_expression(node.value),
            )

        if isinstance(node, ExpressionStatement):
            return ExpressionStatement(
                line=node.line,
                expression=self.fold_expression(node.expression),
            )

        if isinstance(node, IfStatement):
            return IfStatement(
                line=node.line,
                condition=self.fold_expression(node.condition),
                then_branch=self.fold_statement(node.then_branch),
                else_branch=(
                    None
                    if node.else_branch is None
                    else self.fold_statement(node.else_branch)
                ),
            )

        if isinstance(node, WhileStatement):
            return WhileStatement(
                line=node.line,
                condition=self.fold_expression(node.condition),
                body=self.fold_statement(node.body),
            )

        if isinstance(node, ForStatement):
            return ForStatement(
                line=node.line,
                initializer=(
                    None if node.initializer is None else self.fold_for_clause(node.initializer)
                ),
                condition=None if node.condition is None else self.fold_expression(node.condition),
                update=None if node.update is None else self.fold_for_clause(node.update),
                body=self.fold_statement(node.body),
            )

        if isinstance(node, ReturnStatement):
            return ReturnStatement(
                line=node.line,
                value=None if node.value is None else self.fold_expression(node.value),
            )

        if isinstance(node, (BreakStatement, ContinueStatement)):
            return node

        raise ValueError(f"No constant-folding rule for {type(node).__name__}")

    def fold_for_clause(self, node):
        if isinstance(node, Declaration):
            return self.fold_statement(node)

        if isinstance(node, Assignment):
            return self.fold_statement(node)

        return self.fold_expression(node)

    def fold_expression(self, node):
        if isinstance(node, Literal):
            return node

        if isinstance(node, UpdateExpression):
            return node

        if isinstance(node, UnaryOp):
            operand = self.fold_expression(node.operand)
            folded = self._fold_unary(node.operator, operand, node.line)
            if folded is not None:
                return folded

            return UnaryOp(
                line=node.line,
                operator=node.operator,
                operand=operand,
                prefix=node.prefix,
            )

        if isinstance(node, BinaryOp):
            left = self.fold_expression(node.left)
            right = self.fold_expression(node.right)
            folded = self._fold_binary(node.operator, left, right, node.line)
            if folded is not None:
                return folded

            return BinaryOp(
                line=node.line,
                operator=node.operator,
                left=left,
                right=right,
            )

        return node

    def _fold_unary(self, operator: str, operand, line: int):
        if not isinstance(operand, Literal):
            return None

        if operand.value_type not in NUMERIC_LITERAL_TYPES:
            return None

        if operator == "+":
            return Literal(line=line, value=+operand.value, value_type=operand.value_type)

        if operator == "-":
            return Literal(line=line, value=-operand.value, value_type=operand.value_type)

        return None

    def _fold_binary(self, operator: str, left, right, line: int):
        if not isinstance(left, Literal) or not isinstance(right, Literal):
            return None

        if operator in {"+", "-", "*", "/", "%"}:
            return self._fold_arithmetic(operator, left, right, line)

        if operator in {"==", "!=", ">", "<", ">=", "<="}:
            return self._fold_comparison(operator, left, right, line)

        return None

    def _fold_arithmetic(self, operator: str, left: Literal, right: Literal, line: int):
        if left.value_type not in NUMERIC_LITERAL_TYPES or right.value_type not in NUMERIC_LITERAL_TYPES:
            return None

        if operator in {"/", "%"} and right.value == 0:
            return None

        if operator == "+":
            value = left.value + right.value
        elif operator == "-":
            value = left.value - right.value
        elif operator == "*":
            value = left.value * right.value
        elif operator == "/":
            if left.value_type == right.value_type == "int":
                value = int(left.value / right.value)
                return Literal(line=line, value=value, value_type="int")
            value = left.value / right.value
        elif operator == "%":
            value = left.value % right.value
        else:
            return None

        result_type = "float" if "float" in {left.value_type, right.value_type} else "int"
        return Literal(line=line, value=value, value_type=result_type)

    def _fold_comparison(self, operator: str, left: Literal, right: Literal, line: int):
        are_numeric = left.value_type in NUMERIC_LITERAL_TYPES and right.value_type in NUMERIC_LITERAL_TYPES
        same_type = left.value_type == right.value_type
        if not are_numeric and not same_type:
            return None

        if operator == "==":
            value = left.value == right.value
        elif operator == "!=":
            value = left.value != right.value
        elif operator == ">":
            value = left.value > right.value
        elif operator == "<":
            value = left.value < right.value
        elif operator == ">=":
            value = left.value >= right.value
        elif operator == "<=":
            value = left.value <= right.value
        else:
            return None

        return Literal(line=line, value=value, value_type="bool")
