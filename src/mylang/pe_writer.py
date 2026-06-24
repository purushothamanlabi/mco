"""Minimal PE32+ image writer for the MyLang Windows x64 backend."""

from __future__ import annotations

from dataclasses import dataclass
import struct


FILE_ALIGNMENT = 0x200
SECTION_ALIGNMENT = 0x1000
IMAGE_BASE = 0x0000000140000000
PE_HEADER_OFFSET = 0x80


def align(value: int, alignment: int) -> int:
    return (value + alignment - 1) & -alignment


@dataclass(frozen=True, slots=True)
class Section:
    name: str
    data: bytes
    characteristics: int
    rva: int = 0
    raw_offset: int = 0


@dataclass(frozen=True, slots=True)
class PeImage:
    image: bytes
    sections: dict[str, Section]


def build_pe64(sections: list[Section], entry_rva: int, import_rva: int, import_size: int) -> PeImage:
    """Build a console PE32+ executable without a C runtime or linker."""
    if not sections:
        raise ValueError("A PE image requires at least one section")

    header_size, laid_out, size_of_image = layout_sections(sections)
    size_of_code = sum(align(len(section.data), FILE_ALIGNMENT) for section in laid_out if section.characteristics & 0x20)
    size_of_initialized_data = sum(
        align(len(section.data), FILE_ALIGNMENT) for section in laid_out if section.characteristics & 0x40
    )

    image = bytearray(align(max(section.raw_offset + len(section.data) for section in laid_out), FILE_ALIGNMENT))
    image[:2] = b"MZ"
    struct.pack_into("<I", image, 0x3C, PE_HEADER_OFFSET)
    image[PE_HEADER_OFFSET : PE_HEADER_OFFSET + 4] = b"PE\0\0"

    file_header_offset = PE_HEADER_OFFSET + 4
    struct.pack_into(
        "<HHIIIHH",
        image,
        file_header_offset,
        0x8664,
        len(laid_out),
        0,
        0,
        0,
        0xF0,
        0x0022,
    )

    optional_offset = file_header_offset + 20
    optional = bytearray(0xF0)
    struct.pack_into("<H", optional, 0x00, 0x20B)
    struct.pack_into("<BB", optional, 0x02, 1, 0)
    struct.pack_into("<III", optional, 0x04, size_of_code, size_of_initialized_data, 0)
    struct.pack_into("<II", optional, 0x10, entry_rva, laid_out[0].rva)
    struct.pack_into("<Q", optional, 0x18, IMAGE_BASE)
    struct.pack_into("<II", optional, 0x20, SECTION_ALIGNMENT, FILE_ALIGNMENT)
    struct.pack_into("<HHHHHH", optional, 0x28, 6, 0, 0, 0, 6, 0)
    struct.pack_into("<I", optional, 0x34, 0)
    struct.pack_into("<II", optional, 0x38, size_of_image, header_size)
    struct.pack_into("<I", optional, 0x40, 0)
    struct.pack_into("<HH", optional, 0x44, 3, 0)
    struct.pack_into("<QQQQ", optional, 0x48, 0x100000, 0x1000, 0x100000, 0x1000)
    struct.pack_into("<II", optional, 0x68, 0, 16)
    struct.pack_into("<II", optional, 0x70 + 8, import_rva, import_size)
    image[optional_offset : optional_offset + len(optional)] = optional

    section_offset = optional_offset + 0xF0
    for index, section in enumerate(laid_out):
        name = section.name.encode("ascii")[:8].ljust(8, b"\0")
        offset = section_offset + index * 40
        struct.pack_into(
            "<8sIIIIIIHHI",
            image,
            offset,
            name,
            len(section.data),
            section.rva,
            align(len(section.data), FILE_ALIGNMENT),
            section.raw_offset,
            0,
            0,
            0,
            0,
            section.characteristics,
        )
        image[section.raw_offset : section.raw_offset + len(section.data)] = section.data

    return PeImage(bytes(image), {section.name: section for section in laid_out})


def layout_sections(sections: list[Section]) -> tuple[int, list[Section], int]:
    """Return header size and deterministic section RVAs without writing an image."""
    header_size = align(PE_HEADER_OFFSET + 4 + 20 + 0xF0 + len(sections) * 40, FILE_ALIGNMENT)
    next_rva = SECTION_ALIGNMENT
    next_raw = header_size
    laid_out: list[Section] = []

    for section in sections:
        rva = align(next_rva, SECTION_ALIGNMENT)
        raw_offset = align(next_raw, FILE_ALIGNMENT)
        laid_out_section = Section(section.name, section.data, section.characteristics, rva, raw_offset)
        laid_out.append(laid_out_section)
        next_rva = rva + align(len(section.data), SECTION_ALIGNMENT)
        next_raw = raw_offset + align(len(section.data), FILE_ALIGNMENT)

    return header_size, laid_out, align(next_rva, SECTION_ALIGNMENT)
