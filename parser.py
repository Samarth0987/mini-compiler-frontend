from __future__ import annotations

import ply.yacc as yacc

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
    VarDeclarator,
    WhileStatement,
)
from lexer import tokens


_parser_diagnostics = None

precedence = (
    ("nonassoc", "IFX"),
    ("nonassoc", "ELSE"),
    ("left", "EQ", "NEQ", "GT", "LT", "GTE", "LTE"),
    ("left", "PLUS", "MINUS"),
    ("left", "MULT", "DIV", "MOD"),
    ("right", "UMINUS", "UPLUS"),
)


def _report_syntax_error(message: str, line=None) -> None:
    if _parser_diagnostics is None:
        return
    _parser_diagnostics.report(message, phase="syntax", line=line)


def p_program(p):
    "program : type MAIN LPAREN RPAREN block"
    p[0] = Program(line=p.lineno(2), return_type=p[1], name="main", body=p[5])


def p_type(p):
    """type : INT
            | FLOAT
            | CHAR
            | BOOL
            | DOUBLE
            | VOID"""
    p[0] = p[1]


def p_block(p):
    "block : LBRACE statement_list RBRACE"
    p[0] = Block(line=p.lineno(1), statements=p[2])


def p_statement_list_recursive(p):
    "statement_list : statement_list statement"
    statements = p[1]
    if p[2] is not None:
        statements.append(p[2])
    p[0] = statements


def p_statement_list_empty(p):
    "statement_list : empty"
    p[0] = []


def p_statement(p):
    """statement : declaration SEMI
                 | assignment SEMI
                 | expression SEMI
                 | return_stmt SEMI
                 | break_stmt SEMI
                 | continue_stmt SEMI
                 | if_stmt
                 | while_stmt
                 | for_stmt
                 | block"""
    value = p[1]
    if isinstance(value, (Identifier, Literal, UnaryOp, UpdateExpression, BinaryOp)):
        p[0] = ExpressionStatement(line=value.line, expression=value)
    else:
        p[0] = value


def p_statement_error(p):
    "statement : error SEMI"
    line = p.lineno(1) or None
    _report_syntax_error("Syntax error: invalid statement", line=line)
    p[0] = None


def p_declaration(p):
    "declaration : type declarator_list"
    p[0] = Declaration(line=p.lineno(1), var_type=p[1], declarators=p[2])


def p_declarator_list_single(p):
    "declarator_list : declarator"
    p[0] = [p[1]]


def p_declarator_list_many(p):
    "declarator_list : declarator_list COMMA declarator"
    declarators = p[1]
    declarators.append(p[3])
    p[0] = declarators


def p_declarator_name(p):
    "declarator : ID"
    p[0] = VarDeclarator(line=p.lineno(1), name=p[1])


def p_declarator_initializer(p):
    "declarator : ID EQUALS expression"
    p[0] = VarDeclarator(line=p.lineno(1), name=p[1], initializer=p[3])


def p_assignment(p):
    "assignment : ID EQUALS expression"
    p[0] = Assignment(line=p.lineno(1), target=p[1], value=p[3])


def p_return_stmt(p):
    """return_stmt : RETURN
                   | RETURN expression"""
    value = p[2] if len(p) == 3 else None
    p[0] = ReturnStatement(line=p.lineno(1), value=value)


def p_break_stmt(p):
    "break_stmt : BREAK"
    p[0] = BreakStatement(line=p.lineno(1))


def p_continue_stmt(p):
    "continue_stmt : CONTINUE"
    p[0] = ContinueStatement(line=p.lineno(1))


def p_if_stmt(p):
    "if_stmt : IF LPAREN expression RPAREN statement %prec IFX"
    p[0] = IfStatement(line=p.lineno(1), condition=p[3], then_branch=p[5])


def p_if_else_stmt(p):
    "if_stmt : IF LPAREN expression RPAREN statement ELSE statement"
    p[0] = IfStatement(
        line=p.lineno(1),
        condition=p[3],
        then_branch=p[5],
        else_branch=p[7],
    )


def p_while_stmt(p):
    "while_stmt : WHILE LPAREN expression RPAREN statement"
    p[0] = WhileStatement(line=p.lineno(1), condition=p[3], body=p[5])


def p_for_stmt(p):
    "for_stmt : FOR LPAREN for_init_opt SEMI expression_opt SEMI for_update_opt RPAREN statement"
    p[0] = ForStatement(
        line=p.lineno(1),
        initializer=p[3],
        condition=p[5],
        update=p[7],
        body=p[9],
    )


def p_for_init_opt(p):
    """for_init_opt : for_init
                    | empty"""
    p[0] = p[1]


def p_for_init(p):
    """for_init : declaration
                | assignment
                | expression"""
    p[0] = p[1]


def p_expression_opt(p):
    """expression_opt : expression
                      | empty"""
    p[0] = p[1]


def p_for_update_opt(p):
    """for_update_opt : for_update
                      | empty"""
    p[0] = p[1]


def p_for_update(p):
    """for_update : assignment
                  | expression"""
    p[0] = p[1]


def p_expression_binary(p):
    """expression : expression PLUS expression
                  | expression MINUS expression
                  | expression MULT expression
                  | expression DIV expression
                  | expression MOD expression
                  | expression EQ expression
                  | expression NEQ expression
                  | expression GT expression
                  | expression LT expression
                  | expression GTE expression
                  | expression LTE expression"""
    p[0] = BinaryOp(line=p.lineno(2), operator=p[2], left=p[1], right=p[3])


def p_expression_group(p):
    "expression : LPAREN expression RPAREN"
    p[0] = p[2]


def p_expression_unary(p):
    """expression : MINUS expression %prec UMINUS
                  | PLUS expression %prec UPLUS"""
    p[0] = UnaryOp(line=p.lineno(1), operator=p[1], operand=p[2], prefix=True)


def p_expression_update_prefix(p):
    """expression : INCR ID
                  | DECR ID"""
    p[0] = UpdateExpression(
        line=p.lineno(1),
        operator=p[1],
        operand=Identifier(line=p.lineno(2), name=p[2]),
        prefix=True,
    )


def p_expression_update_postfix(p):
    """expression : ID INCR
                  | ID DECR"""
    p[0] = UpdateExpression(
        line=p.lineno(1),
        operator=p[2],
        operand=Identifier(line=p.lineno(1), name=p[1]),
        prefix=False,
    )


def p_expression_identifier(p):
    "expression : ID"
    p[0] = Identifier(line=p.lineno(1), name=p[1])


def p_expression_number(p):
    "expression : NUMBER"
    value_type = "float" if isinstance(p[1], float) else "int"
    p[0] = Literal(line=p.lineno(1), value=p[1], value_type=value_type)


def p_expression_character(p):
    "expression : CHARACTER"
    p[0] = Literal(line=p.lineno(1), value=p[1], value_type="char")


def p_expression_string(p):
    "expression : STRING"
    p[0] = Literal(line=p.lineno(1), value=p[1], value_type="string")


def p_expression_true(p):
    "expression : TRUE"
    p[0] = Literal(line=p.lineno(1), value=True, value_type="bool")


def p_expression_false(p):
    "expression : FALSE"
    p[0] = Literal(line=p.lineno(1), value=False, value_type="bool")


def p_empty(p):
    "empty :"
    p[0] = None


def p_error(p):
    if p is None:
        _report_syntax_error("Syntax error: unexpected end of input")
        return

    _report_syntax_error(f"Syntax error: unexpected token '{p.value}'", line=p.lineno)


class TokenBuffer:
    def __init__(self, token_stream):
        self._token_stream = token_stream
        self._index = 0
        self.lineno = 1
        self.lexpos = 0

    def token(self):
        if self._index >= len(self._token_stream):
            return None

        token = self._token_stream[self._index]
        self._index += 1
        self.lineno = getattr(token, "lineno", self.lineno)
        self.lexpos = getattr(token, "lexpos", self.lexpos)
        return token


parser = yacc.yacc(start="program", write_tables=False, debug=False)


def parse_tokens(token_stream, diagnostics):
    global _parser_diagnostics

    _parser_diagnostics = diagnostics
    try:
        return parser.parse(lexer=TokenBuffer(token_stream), tracking=True)
    finally:
        _parser_diagnostics = None
