from __future__ import annotations

import argparse
from dataclasses import dataclass
from pprint import pprint
from typing import Optional

from ast_nodes import ast_to_dict
from diagnostics import DiagnosticBag
from lexer import tokenize
from optimizer import ConstantFolder
from parser import parse_tokens
from semantic import SemanticAnalyzer, Symbol
from tac import TACGenerator


@dataclass
class FrontEndResult:
    tokens: list
    ast: Optional[object]
    diagnostics: DiagnosticBag
    symbols: list[Symbol]
    three_address_code: list[str]

    def messages(self) -> list[str]:
        return self.diagnostics.to_messages()


def analyze_code(code_string: str) -> FrontEndResult:
    diagnostics = DiagnosticBag()

    token_stream = tokenize(code_string, diagnostics)
    ast = None
    symbols: list[Symbol] = []
    three_address_code: list[str] = []

    if not diagnostics.has_errors("lexical"):
        ast = parse_tokens(token_stream, diagnostics)

    if ast is not None and not diagnostics.has_errors("syntax"):
        ast = ConstantFolder().fold(ast)
        semantic_analyzer = SemanticAnalyzer(diagnostics)
        semantic_analyzer.analyze(ast)
        symbols = semantic_analyzer.symbols

        if not diagnostics.has_errors():
            three_address_code = TACGenerator().generate(ast)

    return FrontEndResult(
        tokens=token_stream,
        ast=ast,
        diagnostics=diagnostics,
        symbols=symbols,
        three_address_code=three_address_code,
    )


def run_code(code_string: str) -> list[str]:
    return analyze_code(code_string).messages()


def format_symbol_table(symbols: list[Symbol]) -> list[str]:
    if not symbols:
        return ["  <empty>"]

    headers = ("Name", "Type", "Scope", "Line", "Initialized")
    rows = [
        (
            symbol.name,
            symbol.symbol_type,
            str(symbol.scope_level),
            str(symbol.line),
            "yes" if symbol.initialized else "no",
        )
        for symbol in symbols
    ]

    widths = [
        max(len(header), max(len(row[index]) for row in rows))
        for index, header in enumerate(headers)
    ]

    header_line = "  " + " | ".join(
        header.ljust(widths[index]) for index, header in enumerate(headers)
    )
    separator_line = "  " + "-+-".join("-" * width for width in widths)
    row_lines = [
        "  " + " | ".join(value.ljust(widths[index]) for index, value in enumerate(row))
        for row in rows
    ]
    return [header_line, separator_line, *row_lines]


def format_three_address_code(instructions: list[str]) -> list[str]:
    if not instructions:
        return ["  <not generated>"]

    width = len(str(len(instructions)))
    return [f"  {index:>{width}}. {instruction}" for index, instruction in enumerate(instructions, 1)]


if __name__ == "__main__":
    import os
    import sys

    cli = argparse.ArgumentParser(description="Mini compiler front-end")
    cli.add_argument(
        "filename",
        nargs="?",
        default="test_code.txt",
        help="Source file to analyze",
    )
    cli.add_argument(
        "--ast",
        action="store_true",
        help="Print the optimized AST after constant folding",
    )
    cli.add_argument(
        "--symbols",
        action="store_true",
        help="Print the symbol table collected during semantic analysis",
    )
    cli.add_argument(
        "--tac",
        action="store_true",
        help="Print the generated three-address code",
    )
    args = cli.parse_args()

    filename = args.filename
    if not os.path.exists(filename):
        print(f"File '{filename}' not found.")
        sys.exit(1)

    with open(filename, "r", encoding="utf-8") as file:
        code = file.read()

    result = analyze_code(code)
    errors = result.messages()

    if errors:
        print("Errors found:" if result.diagnostics.has_errors() else "Warnings found:")
        for err in errors:
            print(f"  -> {err}")
    else:
        print("No issues found.")

    if args.ast:
        print("\nAST:")
        if result.ast is None:
            print("  <not generated>")
        else:
            pprint(ast_to_dict(result.ast), sort_dicts=False)

    if args.symbols:
        print("\nSymbol Table:")
        for line in format_symbol_table(result.symbols):
            print(line)

    if args.tac:
        print("\nThree-Address Code:")
        for line in format_three_address_code(result.three_address_code):
            print(line)
