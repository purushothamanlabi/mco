"""Direct x86-64 Windows PE backend for MyLang."""

from __future__ import annotations

from dataclasses import dataclass
import struct

from .ast_nodes import BinOp, Expression, Identifier, Literal
from .native_ir import NativeProgram, Print, Store
from .pe_writer import PeImage, Section, align, build_pe64, layout_sections


TEXT_CHARACTERISTICS = 0x60000020
RDATA_CHARACTERISTICS = 0x40000040
DATA_CHARACTERISTICS = 0xC0000040
IDATA_CHARACTERISTICS = 0xC0000040


class NativeCodeError(ValueError):
    """Raised when MyLang cannot be represented by the native MVP backend."""


class CodeBuffer:
    """Small x86-64 byte emitter with internal-label and RVA fixups."""

    def __init__(self) -> None:
        self.data = bytearray()
        self.labels: dict[str, int] = {}
        self._internal_fixups: list[tuple[int, str]] = []
        self._rva_fixups: list[tuple[int, str]] = []

    @property
    def offset(self) -> int:
        return len(self.data)

    def emit(self, *values: int | bytes | bytearray) -> None:
        for value in values:
            if isinstance(value, int):
                self.data.append(value)
            else:
                self.data.extend(value)

    def emit_u32(self, value: int = 0) -> None:
        self.data.extend(struct.pack("<I", value & 0xFFFFFFFF))

    def emit_i32(self, value: int = 0) -> None:
        self.data.extend(struct.pack("<i", value))

    def emit_i64(self, value: int) -> None:
        self.data.extend(struct.pack("<q", value))

    def label(self, name: str) -> None:
        if name in self.labels:
            raise NativeCodeError(f"Duplicate machine-code label: {name}")
        self.labels[name] = self.offset

    def branch(self, opcode: bytes, target: str) -> None:
        self.emit(opcode)
        position = self.offset
        self.emit_i32()
        self._internal_fixups.append((position, target))

    def call_label(self, target: str) -> None:
        self.branch(b"\xE8", target)

    def rip_relative(self, opcode: bytes, target: str) -> None:
        self.emit(opcode)
        position = self.offset
        self.emit_i32()
        self._rva_fixups.append((position, target))

    def patch(self, text_rva: int, external_rvas: dict[str, int]) -> bytes:
        for position, target in self._internal_fixups:
            try:
                target_offset = self.labels[target]
            except KeyError as error:
                raise NativeCodeError(f"Unknown machine-code label: {target}") from error
            struct.pack_into("<i", self.data, position, target_offset - (position + 4))

        for position, target in self._rva_fixups:
            try:
                target_rva = external_rvas[target]
            except KeyError as error:
                raise NativeCodeError(f"Unknown RVA target: {target}") from error
            struct.pack_into("<i", self.data, position, target_rva - (text_rva + position + 4))
        return bytes(self.data)


class DataPool:
    def __init__(self) -> None:
        self.data = bytearray()
        self.offsets: dict[str, int] = {}
        self._strings: dict[str, str] = {}
        self._floats: dict[float, str] = {}
        self.add("newline", b"\n")
        self.add("minus", b"-")
        self.add("dot", b".")
        self.add_float(1_000_000.0, "million")
        self.add_float(0.5, "half")

    def add(self, name: str, value: bytes, alignment: int = 1) -> str:
        if name in self.offsets:
            return name
        padding = (-len(self.data)) % alignment
        self.data.extend(b"\0" * padding)
        self.offsets[name] = len(self.data)
        self.data.extend(value)
        return name

    def add_string(self, value: str) -> str:
        if value not in self._strings:
            name = f"string_{len(self._strings)}"
            self._strings[value] = self.add(name, value.encode("utf-8") + b"\0")
        return self._strings[value]

    def add_float(self, value: float, name: str | None = None) -> str:
        if value not in self._floats:
            label = name or f"float_{len(self._floats)}"
            self._floats[value] = self.add(label, struct.pack("<d", value), 8)
        return self._floats[value]

    def prepare_expression(self, expression: Expression) -> None:
        if isinstance(expression, Literal):
            if expression.lit_type == "str":
                self.add_string(str(expression.value))
            elif expression.lit_type == "float":
                self.add_float(float(expression.value))
            return
        if isinstance(expression, BinOp):
            self.prepare_expression(expression.left)
            self.prepare_expression(expression.right)


@dataclass(frozen=True, slots=True)
class ImportTable:
    data: bytes
    iat_rvas: dict[str, int]


def build_import_table(base_rva: int) -> ImportTable:
    functions = ["GetStdHandle", "WriteFile", "ExitProcess"]
    data = bytearray(40 + (len(functions) + 1) * 16)
    ilt_offset = 40
    iat_offset = ilt_offset + (len(functions) + 1) * 8
    cursor = iat_offset + (len(functions) + 1) * 8

    dll_offset = cursor
    data.extend(b"KERNEL32.dll\0")
    cursor = len(data)
    if cursor % 2:
        data.append(0)
        cursor += 1

    name_offsets: list[int] = []
    for function in functions:
        name_offsets.append(cursor)
        data.extend(b"\0\0" + function.encode("ascii") + b"\0")
        cursor = len(data)
        if cursor % 2:
            data.append(0)
            cursor += 1

    struct.pack_into(
        "<IIIII",
        data,
        0,
        base_rva + ilt_offset,
        0,
        0,
        base_rva + dll_offset,
        base_rva + iat_offset,
    )
    iat_rvas: dict[str, int] = {}
    for index, (function, name_offset) in enumerate(zip(functions, name_offsets)):
        hint_name_rva = base_rva + name_offset
        struct.pack_into("<Q", data, ilt_offset + index * 8, hint_name_rva)
        struct.pack_into("<Q", data, iat_offset + index * 8, hint_name_rva)
        iat_rvas[function] = base_rva + iat_offset + index * 8

    return ImportTable(bytes(data), iat_rvas)


class NativeBackend:
    """Compile lowered MyLang operations to a standalone Windows x64 executable."""

    def compile(self, program: NativeProgram) -> PeImage:
        pool = DataPool()
        for statement in program.statements:
            if isinstance(statement, (Store, Print)):
                pool.prepare_expression(statement.value)

        text = self._emit_text(program, pool)
        imports_template = build_import_table(0)
        provisional_sections = [
            Section(".text", bytes(text.data), TEXT_CHARACTERISTICS),
            Section(".rdata", bytes(pool.data), RDATA_CHARACTERISTICS),
            Section(".data", b"\0" * 8, DATA_CHARACTERISTICS),
            Section(".idata", imports_template.data, IDATA_CHARACTERISTICS),
        ]
        _, laid_out, _ = layout_sections(provisional_sections)
        sections = {section.name: section for section in laid_out}
        imports = build_import_table(sections[".idata"].rva)
        external_rvas = {
            **{name: sections[".rdata"].rva + offset for name, offset in pool.offsets.items()},
            "bytes_written": sections[".data"].rva,
            **{f"iat_{name}": rva for name, rva in imports.iat_rvas.items()},
        }
        text_bytes = text.patch(sections[".text"].rva, external_rvas)
        final_sections = [
            Section(".text", text_bytes, TEXT_CHARACTERISTICS),
            Section(".rdata", bytes(pool.data), RDATA_CHARACTERISTICS),
            Section(".data", b"\0" * 8, DATA_CHARACTERISTICS),
            Section(".idata", imports.data, IDATA_CHARACTERISTICS),
        ]
        return build_pe64(
            final_sections,
            sections[".text"].rva + text.labels["entry"],
            sections[".idata"].rva,
            len(imports.data),
        )

    def _emit_text(self, program: NativeProgram, pool: DataPool) -> CodeBuffer:
        code = CodeBuffer()
        code.label("entry")
        self._emit_prologue(code, align(32 + len(program.slots) * 8, 16))
        for statement in program.statements:
            if isinstance(statement, Store):
                self._emit_expression(code, statement.value, statement.slot.value_type, program, pool)
                self._emit_store_slot(code, statement.slot.offset, statement.slot.value_type)
            elif isinstance(statement, Print):
                self._emit_expression(code, statement.value, statement.value_type, program, pool)
                if statement.value_type == "int":
                    code.emit(b"\x48\x89\xC1")  # mov rcx, rax
                    code.call_label("print_int")
                elif statement.value_type == "str":
                    code.emit(b"\x48\x89\xC1")  # mov rcx, rax
                    code.call_label("print_string")
                elif statement.value_type == "float":
                    code.call_label("print_float")
                else:
                    raise NativeCodeError(f"Unsupported log type: {statement.value_type}")
        code.emit(b"\x31\xC9")  # xor ecx, ecx
        self._emit_call_iat(code, "iat_ExitProcess")
        code.emit(0xCC)

        self._emit_write_bytes(code)
        self._emit_int_raw(code)
        self._emit_print_int(code)
        self._emit_print_string(code)
        self._emit_print_float(code)
        return code

    def _emit_expression(
        self,
        code: CodeBuffer,
        expression: Expression,
        value_type: str,
        program: NativeProgram,
        pool: DataPool,
    ) -> None:
        if value_type == "float":
            self._emit_float_expression(code, expression, program, pool)
        else:
            self._emit_integer_or_string_expression(code, expression, program, pool)

    def _emit_integer_or_string_expression(
        self, code: CodeBuffer, expression: Expression, program: NativeProgram, pool: DataPool
    ) -> None:
        if isinstance(expression, Literal):
            if expression.lit_type == "int":
                value = int(expression.value)
                if not -(2**63) <= value < 2**63:
                    raise NativeCodeError("Integer literal is outside the signed 64-bit range")
                code.emit(b"\x48\xB8")
                code.emit_i64(value)
                return
            if expression.lit_type == "str":
                self._emit_lea_rax_rip(code, pool.add_string(str(expression.value)))
                return
        if isinstance(expression, Identifier):
            slot = program.slots[expression.name]
            code.emit(b"\x48\x8B\x85")
            code.emit_i32(-slot.offset)
            return
        if isinstance(expression, BinOp):
            self._emit_integer_or_string_expression(code, expression.left, program, pool)
            code.emit(0x50)  # push rax
            self._emit_integer_or_string_expression(code, expression.right, program, pool)
            code.emit(0x59)  # pop rcx
            if expression.op == "+":
                code.emit(b"\x48\x01\xC1")  # add rcx, rax
                code.emit(b"\x48\x89\xC8")  # mov rax, rcx
            elif expression.op == "-":
                code.emit(b"\x48\x29\xC1")
                code.emit(b"\x48\x89\xC8")
            elif expression.op == "*":
                code.emit(b"\x48\x0F\xAF\xC8")
                code.emit(b"\x48\x89\xC8")
            elif expression.op == "/":
                code.emit(b"\x49\x89\xC0")  # mov r8, rax
                code.emit(b"\x48\x89\xC8")  # mov rax, rcx
                code.emit(b"\x48\x99")  # cqo
                code.emit(b"\x49\xF7\xF8")  # idiv r8
            else:
                raise NativeCodeError(f"Unsupported integer operator: {expression.op}")
            return
        raise NativeCodeError(f"Expected integer or string expression, got {type(expression).__name__}")

    def _emit_float_expression(
        self, code: CodeBuffer, expression: Expression, program: NativeProgram, pool: DataPool
    ) -> None:
        if isinstance(expression, Literal) and expression.lit_type == "float":
            self._emit_movsd_xmm0_rip(code, pool.add_float(float(expression.value)))
            return
        if isinstance(expression, Identifier):
            slot = program.slots[expression.name]
            code.emit(b"\xF2\x0F\x10\x85")
            code.emit_i32(-slot.offset)
            return
        if isinstance(expression, BinOp):
            self._emit_float_expression(code, expression.left, program, pool)
            code.emit(b"\x48\x83\xEC\x08")
            code.emit(b"\xF2\x0F\x11\x04\x24")
            self._emit_float_expression(code, expression.right, program, pool)
            code.emit(b"\xF2\x0F\x10\x0C\x24")
            code.emit(b"\x48\x83\xC4\x08")
            opcode = {"+": b"\xF2\x0F\x58\xC8", "-": b"\xF2\x0F\x5C\xC8", "*": b"\xF2\x0F\x59\xC8", "/": b"\xF2\x0F\x5E\xC8"}.get(expression.op)
            if opcode is None:
                raise NativeCodeError(f"Unsupported float operator: {expression.op}")
            code.emit(opcode)
            code.emit(b"\x66\x0F\x28\xC1")  # movapd xmm0, xmm1
            return
        raise NativeCodeError(f"Expected float expression, got {type(expression).__name__}")

    @staticmethod
    def _emit_prologue(code: CodeBuffer, frame_size: int) -> None:
        code.emit(b"\x55\x48\x89\xE5\x48\x81\xEC")
        code.emit_i32(frame_size)

    @staticmethod
    def _emit_epilogue(code: CodeBuffer) -> None:
        code.emit(b"\xC9\xC3")

    @staticmethod
    def _emit_store_slot(code: CodeBuffer, offset: int, value_type: str) -> None:
        if value_type == "float":
            code.emit(b"\xF2\x0F\x11\x85")
        else:
            code.emit(b"\x48\x89\x85")
        code.emit_i32(-offset)

    @staticmethod
    def _emit_call_iat(code: CodeBuffer, target: str) -> None:
        code.rip_relative(b"\xFF\x15", target)

    @staticmethod
    def _emit_lea_rax_rip(code: CodeBuffer, target: str) -> None:
        code.rip_relative(b"\x48\x8D\x05", target)

    @staticmethod
    def _emit_lea_rcx_rip(code: CodeBuffer, target: str) -> None:
        code.rip_relative(b"\x48\x8D\x0D", target)

    @staticmethod
    def _emit_movsd_xmm0_rip(code: CodeBuffer, target: str) -> None:
        code.rip_relative(b"\xF2\x0F\x10\x05", target)

    def _emit_write_newline(self, code: CodeBuffer) -> None:
        self._emit_lea_rcx_rip(code, "newline")
        code.emit(b"\x48\xC7\xC2\x01\x00\x00\x00")
        code.call_label("write_bytes")

    def _emit_write_bytes(self, code: CodeBuffer) -> None:
        code.label("write_bytes")
        self._emit_prologue(code, 0x60)
        code.emit(b"\x48\x89\x4D\xF8")  # mov [rbp-8], rcx
        code.emit(b"\x48\x89\x55\xF0")  # mov [rbp-16], rdx
        code.emit(b"\x48\xC7\xC1\xF5\xFF\xFF\xFF")  # mov rcx, -11
        self._emit_call_iat(code, "iat_GetStdHandle")
        code.emit(b"\x48\x89\xC1")  # mov rcx, rax
        code.emit(b"\x48\x8B\x55\xF8")  # mov rdx, [rbp-8]
        code.emit(b"\x4C\x8B\x45\xF0")  # mov r8, [rbp-16]
        code.rip_relative(b"\x4C\x8D\x0D", "bytes_written")
        code.emit(b"\x48\xC7\x44\x24\x20\x00\x00\x00\x00")
        self._emit_call_iat(code, "iat_WriteFile")
        self._emit_epilogue(code)

    def _emit_int_raw(self, code: CodeBuffer) -> None:
        code.label("print_int_raw")
        self._emit_prologue(code, 0x80)
        code.emit(b"\x4C\x8D\x5D\xE0")  # lea r11, [rbp-32]
        code.emit(b"\x4D\x89\xD8")  # mov r8, r11
        code.emit(b"\x48\x89\xC8")  # mov rax, rcx
        code.emit(b"\x45\x31\xC9")  # xor r9d, r9d
        code.emit(b"\x48\x85\xC0")
        code.branch(b"\x0F\x89", "int_positive")
        code.emit(b"\x48\xF7\xD8")  # neg rax
        code.emit(b"\x41\xB1\x01")  # mov r9b, 1
        code.label("int_positive")
        code.emit(b"\x49\xC7\xC2\x0A\x00\x00\x00")  # mov r10, 10
        code.label("int_digit_loop")
        code.emit(b"\x48\x31\xD2")
        code.emit(b"\x49\xF7\xF2")  # div r10
        code.emit(b"\x80\xC2\x30")  # add dl, '0'
        code.emit(b"\x49\xFF\xC8")  # dec r8
        code.emit(b"\x41\x88\x10")  # mov [r8], dl
        code.emit(b"\x48\x85\xC0")
        code.branch(b"\x0F\x85", "int_digit_loop")
        code.emit(b"\x4D\x85\xC9")
        code.branch(b"\x0F\x84", "int_without_sign")
        code.emit(b"\x49\xFF\xC8")
        code.emit(b"\x41\xC6\x00\x2D")
        code.label("int_without_sign")
        code.emit(b"\x4C\x89\xDA")  # mov rdx, r11
        code.emit(b"\x4C\x29\xC2")  # sub rdx, r8
        code.emit(b"\x4C\x89\xC1")  # mov rcx, r8
        code.call_label("write_bytes")
        self._emit_epilogue(code)

    def _emit_print_int(self, code: CodeBuffer) -> None:
        code.label("print_int")
        self._emit_prologue(code, 0x20)
        code.call_label("print_int_raw")
        self._emit_write_newline(code)
        self._emit_epilogue(code)

    def _emit_print_string(self, code: CodeBuffer) -> None:
        code.label("print_string")
        self._emit_prologue(code, 0x30)
        code.emit(b"\x48\x89\x4D\xF8")  # mov [rbp-8], rcx
        code.emit(b"\x48\x31\xD2")  # xor rdx, rdx
        code.label("string_length_loop")
        code.emit(b"\x80\x3C\x11\x00")  # cmp byte [rcx+rdx], 0
        code.branch(b"\x0F\x84", "string_length_done")
        code.emit(b"\x48\xFF\xC2")
        code.branch(b"\xE9", "string_length_loop")
        code.label("string_length_done")
        code.emit(b"\x48\x8B\x4D\xF8")
        code.call_label("write_bytes")
        self._emit_write_newline(code)
        self._emit_epilogue(code)

    def _emit_print_float(self, code: CodeBuffer) -> None:
        code.label("print_float")
        self._emit_prologue(code, 0xC0)
        code.emit(b"\xF2\x0F\x11\x45\xF8")  # movsd [rbp-8], xmm0
        code.emit(b"\x66\x0F\x57\xC9")  # xorpd xmm1, xmm1
        code.emit(b"\x66\x0F\x2E\xC1")  # ucomisd xmm0, xmm1
        code.branch(b"\x0F\x83", "float_nonnegative")
        self._emit_lea_rcx_rip(code, "minus")
        code.emit(b"\x48\xC7\xC2\x01\x00\x00\x00")
        code.call_label("write_bytes")
        code.emit(b"\x66\x0F\x57\xC9")
        code.emit(b"\xF2\x0F\x5C\x4D\xF8")  # subsd xmm1, [rbp-8]
        code.emit(b"\xF2\x0F\x11\x4D\xF8")  # movsd [rbp-8], xmm1
        code.label("float_nonnegative")
        code.emit(b"\xF2\x0F\x10\x45\xF8")
        code.emit(b"\xF2\x48\x0F\x2C\xC0")  # cvttsd2si rax, xmm0
        code.emit(b"\x48\x89\x45\xF0")
        code.emit(b"\xF2\x48\x0F\x2A\xC8")  # cvtsi2sd xmm1, rax
        code.emit(b"\xF2\x0F\x5C\xC1")
        self._emit_movsd_xmm0_rip(code, "million")
        code.emit(b"\x66\x0F\x28\xD0")  # movapd xmm2, xmm0
        code.emit(b"\xF2\x0F\x10\x45\xF8")
        code.emit(b"\xF2\x0F\x2C\xC0")
        code.emit(b"\xF2\x48\x0F\x2A\xC8")
        code.emit(b"\xF2\x0F\x5C\xC1")
        code.emit(b"\xF2\x0F\x59\xC2")  # mulsd xmm0, xmm2
        code.rip_relative(b"\xF2\x0F\x58\x05", "half")
        code.emit(b"\xF2\x48\x0F\x2C\xC0")
        code.emit(b"\x48\x3D\x40\x42\x0F\x00")
        code.branch(b"\x0F\x82", "float_fraction_ready")
        code.emit(b"\x48\x2D\x40\x42\x0F\x00")
        code.emit(b"\x48\x83\x45\xF0\x01")
        code.label("float_fraction_ready")
        code.emit(b"\x48\x89\x45\xE8")
        code.emit(b"\x48\x8B\x4D\xF0")
        code.call_label("print_int_raw")
        self._emit_lea_rcx_rip(code, "dot")
        code.emit(b"\x48\xC7\xC2\x01\x00\x00\x00")
        code.call_label("write_bytes")
        code.emit(b"\x4C\x8D\x5D\xA0")  # lea r11, [rbp-96]
        code.emit(b"\x4D\x89\xD8")
        code.emit(b"\x48\x8B\x45\xE8")
        code.emit(b"\x49\xC7\xC2\x0A\x00\x00\x00")
        for _ in range(6):
            code.emit(b"\x48\x31\xD2\x49\xF7\xF2\x80\xC2\x30\x49\xFF\xC8\x41\x88\x10")
        code.emit(b"\x4C\x89\xC1")
        code.emit(b"\x48\xC7\xC2\x06\x00\x00\x00")
        code.call_label("write_bytes")
        self._emit_write_newline(code)
        self._emit_epilogue(code)
