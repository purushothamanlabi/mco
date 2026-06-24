"""Semantic validation and type resolution for MyLang."""

from __future__ import annotations

from .ast_nodes import BinOp, Expression, Identifier, Literal, LogStmt, Program, VarDecl


class SemanticError(Exception):
    """Raised when valid syntax has invalid MyLang meaning."""


class SemanticAnalyzer:
    def __init__(self) -> None:
        self.symbol_table: dict[str, str] = {}

    def analyze(self, program: Program) -> dict[str, str]:
        for statement in program.statements:
            self._check_statement(statement)
        return self.symbol_table.copy()

    def _check_statement(self, statement: VarDecl | LogStmt) -> None:
        if isinstance(statement, VarDecl):
            if statement.name in self.symbol_table:
                raise SemanticError(f"Variable {statement.name!r} is already declared")
            value_type = self.get_type(statement.value)
            if value_type != statement.var_type:
                raise SemanticError(
                    f"Type mismatch for {statement.name!r}: declared {statement.var_type}, "
                    f"got {value_type}"
                )
            self.symbol_table[statement.name] = statement.var_type
            return

        if isinstance(statement, LogStmt):
            self.get_type(statement.value)
            return

        raise SemanticError(f"Unknown statement node: {type(statement).__name__}")

    def get_type(self, expression: Expression) -> str:
        if isinstance(expression, Literal):
            return expression.lit_type

        if isinstance(expression, Identifier):
            try:
                return self.symbol_table[expression.name]
            except KeyError as error:
                raise SemanticError(f"Undefined variable: {expression.name!r}") from error

        if isinstance(expression, BinOp):
            left_type = self.get_type(expression.left)
            right_type = self.get_type(expression.right)
            if left_type != right_type:
                raise SemanticError(
                    f"Cannot apply {expression.op!r} between {left_type} and {right_type}"
                )
            if left_type == "str":
                raise SemanticError("Math operations are not allowed on strings")
            return left_type

        raise SemanticError(f"Unknown expression node: {type(expression).__name__}")
