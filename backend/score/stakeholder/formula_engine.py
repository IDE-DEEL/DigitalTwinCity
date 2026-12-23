"""A restricted expression interpreter for learner-defined criterion formulas."""

from collections.abc import Mapping
from dataclasses import dataclass
from math import isfinite
import re


MAX_FORMULA_LENGTH = 512
MAX_FORMULA_TOKENS = 256
MAX_FORMULA_NODES = 128
MAX_FORMULA_DEPTH = 32
MAX_FUNCTION_ARGUMENTS = 16


class FormulaError(ValueError):
    """Base class for expected formula failures."""


class FormulaValidationError(FormulaError):
    """The expression is not valid in the supported formula language."""


class FormulaEvaluationError(FormulaError):
    """The expression cannot be evaluated with the supplied measurements."""


@dataclass(frozen=True)
class _Token:
    kind: str
    text: str
    position: int


@dataclass(frozen=True)
class _Node:
    kind: str
    value: str | float
    children: tuple["_Node", ...] = ()


_TOKEN = re.compile(
    r"(?P<space>[ \t\r\n]+)"
    r"|(?P<number>(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)"
    r"|(?P<name>[A-Za-z][A-Za-z0-9_]*)"
    r"|(?P<symbol>[+*/(),-])"
)


def _tokenize(formula: str) -> tuple[_Token, ...]:
    if not isinstance(formula, str):
        raise FormulaValidationError("Formula must be a string.")
    if len(formula) > MAX_FORMULA_LENGTH:
        raise FormulaValidationError(
            f"Formula exceeds {MAX_FORMULA_LENGTH} characters."
        )
    tokens = []
    position = 0
    while position < len(formula):
        match = _TOKEN.match(formula, position)
        if match is None:
            raise FormulaValidationError(
                f"Unsupported character at position {position + 1}."
            )
        if match.lastgroup != "space":
            token = match.group()
            kind = token if match.lastgroup == "symbol" else match.lastgroup
            tokens.append(_Token(kind, token, position + 1))
            if len(tokens) > MAX_FORMULA_TOKENS:
                raise FormulaValidationError(
                    f"Formula exceeds {MAX_FORMULA_TOKENS} tokens."
                )
        position = match.end()
    if not tokens:
        raise FormulaValidationError("Formula must not be empty.")
    tokens.append(_Token("end", "", len(formula) + 1))
    return tuple(tokens)


def _finite_number(value, label: str, error_type: type[FormulaError]) -> float:
    # Strict numeric types prevent booleans and implicit string conversion.
    if type(value) not in (int, float):
        raise error_type(f"{label} must be a finite number.")
    try:
        number = float(value)
    except OverflowError:
        raise error_type(f"{label} must be a finite number.") from None
    if not isfinite(number):
        raise error_type(f"{label} must be a finite number.")
    return number


class _Parser:
    """Recursive descent parser with explicit precedence and bounded nesting."""

    def __init__(self, formula: str):
        self.tokens = _tokenize(formula)
        self.index = 0
        self.node_count = 0

    @property
    def current(self) -> _Token:
        return self.tokens[self.index]

    def _take(self) -> _Token:
        token = self.current
        self.index += 1
        return token

    def _expect(self, kind: str) -> None:
        if self.current.kind != kind:
            raise FormulaValidationError(
                f"Expected {kind!r} at position {self.current.position}."
            )
        self._take()

    def _node(self, kind, value, *children) -> _Node:
        self.node_count += 1
        if self.node_count > MAX_FORMULA_NODES:
            raise FormulaValidationError(
                f"Formula exceeds {MAX_FORMULA_NODES} expression nodes."
            )
        return _Node(kind, value, children)

    def parse(self) -> _Node:
        root = self._expression(1)
        if self.current.kind != "end":
            raise FormulaValidationError(
                f"Unexpected token at position {self.current.position}."
            )
        # Left-associative operator chains may be deep without parentheses.
        pending = [(root, 1)]
        while pending:
            node, depth = pending.pop()
            if depth > MAX_FORMULA_DEPTH:
                raise FormulaValidationError(
                    f"Formula exceeds expression depth {MAX_FORMULA_DEPTH}."
                )
            pending.extend((child, depth + 1) for child in node.children)
        return root

    def _expression(self, depth: int) -> _Node:
        left = self._term(depth)
        while self.current.kind in ("+", "-"):
            operator = self._take().kind
            left = self._node("binary", operator, left, self._term(depth))
        return left

    def _term(self, depth: int) -> _Node:
        left = self._unary(depth)
        while self.current.kind in ("*", "/"):
            operator = self._take().kind
            left = self._node("binary", operator, left, self._unary(depth))
        return left

    def _unary(self, depth: int) -> _Node:
        if depth > MAX_FORMULA_DEPTH:
            raise FormulaValidationError(
                f"Formula exceeds nesting depth {MAX_FORMULA_DEPTH}."
            )
        if self.current.kind in ("+", "-"):
            operator = self._take().kind
            return self._node("unary", operator, self._unary(depth + 1))
        return self._primary(depth)

    def _primary(self, depth: int) -> _Node:
        token = self.current
        if token.kind == "number":
            self._take()
            value = _finite_number(
                float(token.text), "Numeric constant", FormulaValidationError
            )
            return self._node("number", value)
        if token.kind == "name":
            self._take()
            return self._node("indicator", token.text)
        if token.kind == "(":
            self._take()
            value = self._expression(depth + 1)
            self._expect(")")
            return value
        raise FormulaValidationError(
            f"Expected a number, indicator or '(' at position {token.position}."
        )


def _evaluate(node: _Node, values: Mapping) -> float:
    if node.kind == "number":
        return node.value
    if node.kind == "indicator":
        return _finite_number(
            values.get(node.value), f"Indicator {node.value!r}", FormulaEvaluationError
        )
    if node.kind == "unary":
        operand = _evaluate(node.children[0], values)
        return operand if node.value == "+" else -operand
    if node.kind == "binary":
        left, right = (_evaluate(child, values) for child in node.children)
        if node.value == "+":
            result = left + right
        elif node.value == "-":
            result = left - right
        elif node.value == "*":
            result = left * right
        elif node.value == "/":
            if right == 0:
                raise FormulaEvaluationError("Division by zero.")
            result = left / right
        else:
            raise FormulaEvaluationError("Unsupported arithmetic operation.")
        return _finite_number(result, "Arithmetic result", FormulaEvaluationError)
    raise FormulaEvaluationError("Unsupported expression.")
