"""Convert MyLang source text into parser tokens."""

from __future__ import annotations

from dataclasses import dataclass


KEYWORDS = {"let", "int", "float", "str", "log"}
SINGLE_CHAR_TOKENS = {
    "+": "OP",
    "-": "OP",
    "*": "OP",
    "/": "OP",
    "=": "ASSIGN",
    "(": "LPAREN",
    ")": "RPAREN",
}


class LexError(SyntaxError):
    """Raised when source text cannot be tokenized."""


@dataclass(frozen=True, slots=True)
class Token:
    kind: str
    value: int | float | str | None
    line: int
    column: int

    def display(self) -> str:
        return f"{self.kind}({self.value!r}) at {self.line}:{self.column}"


def tokenize(source: str) -> list[Token]:
    """Tokenize source text, preserving a NEWLINE token for every source line."""
    tokens: list[Token] = []
    lines = source.splitlines()

    for line_number, line in enumerate(lines, start=1):
        position = 0
        previous_kind: str | None = None

        while position < len(line):
            char = line[position]
            column = position + 1

            if char.isspace():
                position += 1
                continue

            if char == '"':
                value, position = _read_string(line, position, line_number)
                tokens.append(Token("STR_LIT", value, line_number, column))
                previous_kind = "STR_LIT"
                continue

            if _starts_number(line, position, previous_kind):
                kind, value, position = _read_number(line, position, line_number)
                tokens.append(Token(kind, value, line_number, column))
                previous_kind = kind
                continue

            if char.isalpha() or char == "_":
                end = position + 1
                while end < len(line) and (line[end].isalpha() or line[end] == "_"):
                    end += 1
                if end < len(line) and line[end].isdigit():
                    raise LexError(
                        f"Invalid identifier character at {line_number}:{end + 1}: "
                        "names may contain only letters and underscores"
                    )
                word = line[position:end]
                kind = "KEYWORD" if word in KEYWORDS else "IDENT"
                tokens.append(Token(kind, word, line_number, column))
                previous_kind = kind
                position = end
                continue

            kind = SINGLE_CHAR_TOKENS.get(char)
            if kind is not None:
                tokens.append(Token(kind, char, line_number, column))
                previous_kind = kind
                position += 1
                continue

            if char.isdigit():
                raise LexError(
                    f"Invalid identifier character at {line_number}:{column}: "
                    "names may contain only letters and underscores"
                )
            raise LexError(f"Unknown character {char!r} at {line_number}:{column}")

        tokens.append(Token("NEWLINE", "\n", line_number, len(line) + 1))

    eof_line = len(lines) + 1
    tokens.append(Token("EOF", None, eof_line, 1))
    return tokens


def _starts_number(line: str, position: int, previous_kind: str | None) -> bool:
    char = line[position]
    if char.isdigit():
        return True
    return (
        char == "-"
        and position + 1 < len(line)
        and line[position + 1].isdigit()
        and previous_kind in {None, "ASSIGN", "LPAREN", "OP"}
    )


def _read_number(line: str, position: int, line_number: int) -> tuple[str, int | float, int]:
    start = position
    if line[position] == "-":
        position += 1

    while position < len(line) and line[position].isdigit():
        position += 1

    if position < len(line) and line[position] == ".":
        decimal_start = position
        position += 1
        if position == len(line) or not line[position].isdigit():
            raise LexError(f"Malformed float literal at {line_number}:{decimal_start + 1}")
        while position < len(line) and line[position].isdigit():
            position += 1
        return "FLOAT_LIT", float(line[start:position]), position

    return "INT_LIT", int(line[start:position]), position


def _read_string(line: str, position: int, line_number: int) -> tuple[str, int]:
    position += 1
    characters: list[str] = []

    while position < len(line):
        char = line[position]
        if char == '"':
            return "".join(characters), position + 1
        if char == "\\":
            position += 1
            if position == len(line):
                break
            escaped = line[position]
            characters.append({"n": "\n", "t": "\t", '"': '"', "\\": "\\"}.get(escaped, escaped))
        else:
            characters.append(char)
        position += 1

    raise LexError(f"Unterminated string literal at {line_number}:{position + 1}")
