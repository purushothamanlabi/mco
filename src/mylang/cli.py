"""Command-line entry point for the direct-native MyLang compiler."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from .lexer import LexError, tokenize
from .native_backend import NativeBackend, NativeCodeError
from .native_ir import lower
from .parser import ParseError, Parser
from .semantic import SemanticAnalyzer, SemanticError


def compile_file(source_file: Path, output_file: Path | None = None) -> Path:
    """Compile one MyLang file directly to a standalone Windows x64 executable."""
    source_file = source_file.resolve()
    source = source_file.read_text(encoding="utf-8")
    output_file = output_file or source_file.with_suffix(".exe")

    tokens = tokenize(source)
    program = Parser(tokens).parse()
    symbol_table = SemanticAnalyzer().analyze(program)
    native_program = lower(program, symbol_table)
    image = NativeBackend().compile(native_program)
    output_file.write_bytes(image.image)
    return output_file


def main(argv: list[str] | None = None) -> int:
    argument_parser = argparse.ArgumentParser(description="Compile a MyLang .mco file directly to a Windows x64 executable.")
    argument_parser.add_argument("source", type=Path, help="MyLang source file (.mco)")
    args = argument_parser.parse_args(argv)

    if args.source.suffix.lower() != ".mco":
        print("error: source file must use the .mco extension", file=sys.stderr)
        return 2
    if not args.source.is_file():
        print(f"error: source file not found: {args.source}", file=sys.stderr)
        return 2

    try:
        exe_file = compile_file(args.source)
    except (LexError, ParseError, SemanticError, NativeCodeError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    print(f"Built executable: {exe_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
