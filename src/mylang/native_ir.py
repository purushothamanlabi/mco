"""Typed linear intermediate representation for the MyLang native backend."""

from __future__ import annotations

from dataclasses import dataclass

from .ast_nodes import BinOp, Expression, Identifier, Literal, LogStmt, Program, VarDecl


@dataclass(frozen=True, slots=True)
class StackSlot:
    name: str
    value_type: str
    offset: int


@dataclass(frozen=True, slots=True)
class Store:
    slot: StackSlot
    value: Expression


@dataclass(frozen=True, slots=True)
class Print:
    value: Expression
    value_type: str


NativeStatement = Store | Print


@dataclass(frozen=True, slots=True)
class NativeProgram:
    statements: list[NativeStatement]
    slots: dict[str, StackSlot]


def lower(program: Program, symbols: dict[str, str]) -> NativeProgram:
    """Assign stable stack storage and attach resolved types to output operations."""
    slots: dict[str, StackSlot] = {}
    statements: list[NativeStatement] = []

    for statement in program.statements:
        if isinstance(statement, VarDecl):
            slot = StackSlot(statement.name, statement.var_type, (len(slots) + 1) * 8)
            slots[statement.name] = slot
            statements.append(Store(slot, statement.value))
        elif isinstance(statement, LogStmt):
            statements.append(Print(statement.value, expression_type(statement.value, symbols)))
        else:
            raise ValueError(f"Unknown statement node: {type(statement).__name__}")

    return NativeProgram(statements, slots)


def expression_type(expression: Expression, symbols: dict[str, str]) -> str:
    if isinstance(expression, Literal):
        return expression.lit_type
    if isinstance(expression, Identifier):
        return symbols[expression.name]
    if isinstance(expression, BinOp):
        return expression_type(expression.left, symbols)
    raise ValueError(f"Unknown expression node: {type(expression).__name__}")
