"""Parse MyLang tokens into an abstract syntax tree."""

from __future__ import annotations

from .ast_nodes import BinOp, Identifier, Literal, LogStmt, Program, VarDecl
from .lexer import Token


class ParseError(SyntaxError):
    """Raised when tokens do not follow the MyLang grammar."""


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.position = 0

    def parse(self) -> Program:
        statements = []
        self._skip_newlines()
        while self._current.kind != "EOF":
            statements.append(self._parse_statement())
            self._skip_newlines()
        return Program(statements)

    @property
    def _current(self) -> Token:
        return self.tokens[self.position]

    def _consume(self, expected_kind: str, expected_value: str | None = None) -> Token:
        token = self._current
        if token.kind != expected_kind or (
            expected_value is not None and token.value != expected_value
        ):
            wanted = expected_value if expected_value is not None else expected_kind
            raise ParseError(f"Expected {wanted!r} at {token.line}:{token.column}, got {token.display()}")
        self.position += 1
        return token

    def _skip_newlines(self) -> None:
        while self._current.kind == "NEWLINE":
            self.position += 1

    def _parse_statement(self) -> VarDecl | LogStmt:
        token = self._current
        if token.kind == "KEYWORD" and token.value == "let":
            return self._parse_var_decl()
        if token.kind == "KEYWORD" and token.value == "log":
            return self._parse_log_stmt()
        raise ParseError(f"Unexpected token {token.display()}")

    def _parse_var_decl(self) -> VarDecl:
        self._consume("KEYWORD", "let")
        var_type = self._consume("KEYWORD")
        if var_type.value not in {"int", "float", "str"}:
            raise ParseError(f"Expected a type at {var_type.line}:{var_type.column}")
        name = self._consume("IDENT")
        self._consume("ASSIGN")
        value = self._parse_expression()
        self._consume("NEWLINE")
        return VarDecl(str(var_type.value), str(name.value), value)

    def _parse_log_stmt(self) -> LogStmt:
        self._consume("KEYWORD", "log")
        self._consume("LPAREN")
        value = self._parse_expression()
        self._consume("RPAREN")
        self._consume("NEWLINE")
        return LogStmt(value)

    def _parse_expression(self) -> BinOp | Identifier | Literal:
        # MyLang intentionally evaluates all binary operations left-to-right.
        left = self._parse_term()
        while self._current.kind == "OP":
            operator = str(self._consume("OP").value)
            right = self._parse_term()
            left = BinOp(left, operator, right)
        return left

    def _parse_term(self) -> Identifier | Literal:
        token = self._current
        self.position += 1
        if token.kind == "INT_LIT":
            return Literal("int", int(token.value))
        if token.kind == "FLOAT_LIT":
            return Literal("float", float(token.value))
        if token.kind == "STR_LIT":
            return Literal("str", str(token.value))
        if token.kind == "IDENT":
            return Identifier(str(token.value))
        self.position -= 1
        raise ParseError(f"Expected a value at {token.line}:{token.column}, got {token.display()}")
