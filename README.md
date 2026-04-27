# Mini Compiler Front-End

A college-level compiler front-end implemented in Python using PLY.

## Features

- Lexical analysis
- Syntax analysis for a C-like `main()` program
- AST construction
- Semantic analysis with scope handling
- Symbol table generation
- Constant folding
- Three-address code generation
- Warnings for uninitialized variable use and unreachable code

## Supported Constructs

- Variable declarations and assignments
- Arithmetic and comparison expressions
- `if` / `else`
- `while`
- `for`
- `break`
- `continue`
- `return`

## Project Structure

- `lexer.py`: tokenization
- `parser.py`: grammar and AST building
- `ast_nodes.py`: AST node definitions
- `semantic.py`: semantic checks and symbol tracking
- `optimizer.py`: constant folding
- `tac.py`: three-address code generation
- `main.py`: command-line driver

## Setup

```bash
pip install -r requirements.txt
```

## Run

```bash
python3 main.py test_code.txt --ast --symbols --tac
```

## Sample Input

```c
int main() {
    int a = 5;
    int b = a + 1;
    return 0;
}
```

## Output Sections

- Diagnostics
- Optimized AST
- Symbol Table
- Three-Address Code
