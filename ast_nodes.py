from __future__ import annotations

from dataclasses import dataclass, field, fields, is_dataclass
from typing import Any, Optional, Union


@dataclass
class Node:
    line: int


@dataclass
class Program(Node):
    return_type: str
    name: str
    body: "Block"


@dataclass
class Block(Node):
    statements: list["Statement"] = field(default_factory=list)


@dataclass
class VarDeclarator(Node):
    name: str
    initializer: Optional["Expression"] = None


@dataclass
class Declaration(Node):
    var_type: str
    declarators: list[VarDeclarator] = field(default_factory=list)


@dataclass
class Assignment(Node):
    target: str
    value: "Expression"


@dataclass
class ExpressionStatement(Node):
    expression: "Expression"


@dataclass
class IfStatement(Node):
    condition: "Expression"
    then_branch: "Statement"
    else_branch: Optional["Statement"] = None


@dataclass
class WhileStatement(Node):
    condition: "Expression"
    body: "Statement"


@dataclass
class ForStatement(Node):
    initializer: Optional["ForClause"]
    condition: Optional["Expression"]
    update: Optional["ForClause"]
    body: "Statement"


@dataclass
class BreakStatement(Node):
    pass


@dataclass
class ContinueStatement(Node):
    pass


@dataclass
class ReturnStatement(Node):
    value: Optional["Expression"] = None


@dataclass
class Identifier(Node):
    name: str


@dataclass
class Literal(Node):
    value: Any
    value_type: str


@dataclass
class UnaryOp(Node):
    operator: str
    operand: "Expression"
    prefix: bool = True


@dataclass
class UpdateExpression(Node):
    operator: str
    operand: Identifier
    prefix: bool


@dataclass
class BinaryOp(Node):
    operator: str
    left: "Expression"
    right: "Expression"


Statement = Union[
    Block,
    Declaration,
    Assignment,
    ExpressionStatement,
    IfStatement,
    WhileStatement,
    ForStatement,
    BreakStatement,
    ContinueStatement,
    ReturnStatement,
]

Expression = Union[Identifier, Literal, UnaryOp, UpdateExpression, BinaryOp]
ForClause = Union[Declaration, Assignment, Expression]


def ast_to_dict(node):
    if is_dataclass(node):
        result = {"node_type": type(node).__name__}
        for item in fields(node):
            result[item.name] = ast_to_dict(getattr(node, item.name))
        return result

    if isinstance(node, list):
        return [ast_to_dict(item) for item in node]

    return node
