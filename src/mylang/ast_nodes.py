"""Abstract syntax tree nodes for MyLang."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias


@dataclass(slots=True)
class Program:
    statements: list[Statement]


@dataclass(slots=True)
class VarDecl:
    var_type: str
    name: str
    value: Expression


@dataclass(slots=True)
class LogStmt:
    value: Expression


@dataclass(slots=True)
class BinOp:
    left: Expression
    op: str
    right: Expression


@dataclass(slots=True)
class Literal:
    lit_type: str
    value: int | float | str


@dataclass(slots=True)
class Identifier:
    name: str


Statement: TypeAlias = VarDecl | LogStmt
Expression: TypeAlias = BinOp | Literal | Identifier
