from __future__ import annotations

import ply.lex as lex


reserved = {
    "int": "INT",
    "float": "FLOAT",
    "char": "CHAR",
    "return": "RETURN",
    "main": "MAIN",
    "if": "IF",
    "else": "ELSE",
    "while": "WHILE",
    "for": "FOR",
    "break": "BREAK",
    "continue": "CONTINUE",
    "void": "VOID",
    "double": "DOUBLE",
    "bool": "BOOL",
    "true": "TRUE",
    "false": "FALSE",
}

tokens = [
    "ID",
    "NUMBER",
    "CHARACTER",
    "STRING",
    "PLUS",
    "MINUS",
    "MULT",
    "DIV",
    "MOD",
    "INCR",
    "DECR",
    "EQUALS",
    "EQ",
    "NEQ",
    "GT",
    "LT",
    "GTE",
    "LTE",
    "SEMI",
    "COMMA",
    "LPAREN",
    "RPAREN",
    "LBRACE",
    "RBRACE",
] + list(reserved.values())

_current_source = ""
_active_diagnostics = None

t_INCR = r"\+\+"
t_DECR = r"--"
t_EQ = r"=="
t_NEQ = r"!="
t_GTE = r">="
t_LTE = r"<="
t_PLUS = r"\+"
t_MINUS = r"-"
t_MULT = r"\*"
t_DIV = r"/"
t_MOD = r"%"
t_EQUALS = r"="
t_GT = r">"
t_LT = r"<"
t_SEMI = r";"
t_COMMA = r","
t_LPAREN = r"\("
t_RPAREN = r"\)"
t_LBRACE = r"\{"
t_RBRACE = r"\}"


def _decode_escaped_text(raw_text: str) -> str:
    return bytes(raw_text, "utf-8").decode("unicode_escape")


def _find_column(lexpos: int) -> int:
    last_newline = _current_source.rfind("\n", 0, lexpos)
    return lexpos - last_newline


def t_STRING(t):
    r'"([^\\"]|\\.)*"'
    t.value = _decode_escaped_text(t.value[1:-1])
    return t


def t_CHARACTER(t):
    r"\'([^\\']|\\.)\'"
    t.value = _decode_escaped_text(t.value[1:-1])
    return t


def t_ID(t):
    r"[a-zA-Z_][a-zA-Z0-9_]*"
    t.type = reserved.get(t.value, "ID")
    return t


def t_NUMBER(t):
    r"\d+(\.\d+)?([eE][-+]?\d+)?"
    text = t.value
    t.value = float(text) if "." in text or "e" in text.lower() else int(text)
    return t


def t_LINE_COMMENT(t):
    r"//.*"


def t_BLOCK_COMMENT(t):
    r"/\*[\s\S]*?\*/"
    t.lexer.lineno += t.value.count("\n")


t_ignore = " \t"


def t_newline(t):
    r"\n+"
    t.lexer.lineno += len(t.value)


def t_error(t):
    if _active_diagnostics is not None:
        _active_diagnostics.report(
            f"Lexical error: illegal character '{t.value[0]}'",
            phase="lexical",
            line=t.lineno,
            column=_find_column(t.lexpos),
        )
    t.lexer.skip(1)


lexer = lex.lex()


def tokenize(code: str, diagnostics) -> list:
    global _active_diagnostics, _current_source

    _current_source = code
    _active_diagnostics = diagnostics
    lexer.lineno = 1
    lexer.input(code)

    token_stream = []
    while True:
        token = lexer.token()
        if token is None:
            break
        token_stream.append(token)

    _current_source = ""
    _active_diagnostics = None
    return token_stream
