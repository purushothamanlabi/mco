from __future__ import annotations

from contextlib import redirect_stderr
import io
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from mylang import compile_file
from mylang.cli import main
from mylang.lexer import LexError, tokenize
from mylang.native_backend import NativeBackend
from mylang.native_ir import lower
from mylang.parser import Parser
from mylang.semantic import SemanticAnalyzer, SemanticError


class MyLangCompilerTests(unittest.TestCase):
    def parse_and_analyze(self, source: str):
        program = Parser(tokenize(source)).parse()
        symbols = SemanticAnalyzer().analyze(program)
        return program, symbols

    def compile_source(self, source: str, directory: Path) -> Path:
        source_path = directory / "program.mco"
        source_path.write_text(source, encoding="utf-8")
        return compile_file(source_path)

    def test_lowering_assigns_stable_eight_byte_stack_slots(self):
        program, symbols = self.parse_and_analyze(
            'let int count = 1\nlet float price = 2.5\nlet str label = "ok"\n'
        )
        native_program = lower(program, symbols)
        self.assertEqual(native_program.slots["count"].offset, 8)
        self.assertEqual(native_program.slots["price"].offset, 16)
        self.assertEqual(native_program.slots["label"].offset, 24)

    def test_backend_emits_x64_prologue_and_float_constant(self):
        program, symbols = self.parse_and_analyze("let float value = 3.14\nlog(value)\n")
        image = NativeBackend().compile(lower(program, symbols))
        text = image.image[
            image.sections[".text"].raw_offset : image.sections[".text"].raw_offset + 7
        ]
        self.assertEqual(text, b"\x55\x48\x89\xE5\x48\x81\xEC")
        self.assertIn(struct.pack("<d", 3.14), image.image)

    def test_pe_headers_sections_and_kernel_imports(self):
        program, symbols = self.parse_and_analyze('let str message = "hello"\nlog(message)\n')
        image = NativeBackend().compile(lower(program, symbols))
        pe_offset = struct.unpack_from("<I", image.image, 0x3C)[0]
        self.assertEqual(image.image[:2], b"MZ")
        self.assertEqual(image.image[pe_offset : pe_offset + 4], b"PE\0\0")
        self.assertEqual(struct.unpack_from("<H", image.image, pe_offset + 4)[0], 0x8664)
        self.assertEqual(struct.unpack_from("<H", image.image, pe_offset + 24)[0], 0x20B)
        self.assertEqual(set(image.sections), {".text", ".rdata", ".data", ".idata"})
        for section in image.sections.values():
            self.assertEqual(section.rva % 0x1000, 0)
            self.assertEqual(section.raw_offset % 0x200, 0)
        self.assertIn(b"KERNEL32.dll\0", image.image)
        for function in (b"GetStdHandle\0", b"WriteFile\0", b"ExitProcess\0"):
            self.assertIn(function, image.image)

    def test_native_executable_runs_all_mvp_types_and_left_to_right_math(self):
        source = (
            'let int value = 10 - 3 * 2\n'
            'let int negative = -3\n'
            'let float amount = -0.5 + 16.2\n'
            'let str message = "first\\nsecond"\n'
            'log(value)\n'
            'log(negative)\n'
            'log(amount)\n'
            'log(message)\n'
        )
        with tempfile.TemporaryDirectory() as directory_name:
            executable = self.compile_source(source, Path(directory_name))
            self.assertTrue(executable.is_file())
            self.assertFalse(executable.with_suffix(".c").exists())
            result = subprocess.run(
                [str(executable)],
                capture_output=True,
                text=True,
                check=True,
                env={**os.environ, "PATH": ""},
            )
        self.assertEqual(result.stdout, "14\n-3\n15.700000\nfirst\nsecond\n")

    def test_undefined_variable_is_rejected(self):
        program = Parser(tokenize("log(missing)\n")).parse()
        with self.assertRaisesRegex(SemanticError, "Undefined variable"):
            SemanticAnalyzer().analyze(program)

    def test_mixed_numeric_types_are_rejected(self):
        program = Parser(tokenize("let int x = 1\nlet float y = 2.0\nlet float z = x + y\n")).parse()
        with self.assertRaisesRegex(SemanticError, "Cannot apply"):
            SemanticAnalyzer().analyze(program)

    def test_duplicate_variable_is_rejected(self):
        program = Parser(tokenize("let int item = 1\nlet int item = 2\n")).parse()
        with self.assertRaisesRegex(SemanticError, "already declared"):
            SemanticAnalyzer().analyze(program)

    def test_identifier_digits_are_rejected_by_spec(self):
        with self.assertRaisesRegex(LexError, "Invalid identifier"):
            tokenize("let int item1 = 1\n")

    def test_cli_rejects_legacy_ml_extension(self):
        with tempfile.TemporaryDirectory() as directory_name:
            legacy_source = Path(directory_name) / "legacy.ml"
            legacy_source.write_text("let int value = 1\n", encoding="utf-8")
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                result = main([str(legacy_source)])
        self.assertEqual(result, 2)
        self.assertIn(".mco extension", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
