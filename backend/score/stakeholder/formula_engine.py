"""A restricted expression interpreter for learner-defined criterion formulas."""

from collections.abc import Mapping
from dataclasses import dataclass
from math import isfinite
import re
from types import MappingProxyType

from backend.score.stakeholder.catalogue import INDICATOR_CATALOGUE, Scope
from backend.score.stakeholder.models import IndicatorSet, IndicatorValues


MAX_FORMULA_LENGTH = 512
MAX_FORMULA_TOKENS = 256
MAX_FORMULA_NODES = 128
MAX_FORMULA_DEPTH = 32
MAX_FUNCTION_ARGUMENTS = 16

_FUNCTION_ARITY = MappingProxyType({
    "scale": (3, 3),
    "clamp": (3, 3),
    "min": (1, MAX_FUNCTION_ARGUMENTS),
    "max": (1, MAX_FUNCTION_ARGUMENTS),
})


class FormulaError(ValueError):
    """Base class for expected formula failures."""


class FormulaValidationError(FormulaError):
    """The expression is not valid in the supported formula language."""


class FormulaEvaluationError(FormulaError):
    """The expression cannot be evaluated with the supplied measurements."""


class MissingIndicatorError(FormulaEvaluationError):
    """A required indicator has no available measurement."""

    def __init__(self, indicator: str):
        self.indicator = indicator
        super().__init__(f"Missing value for indicator {indicator!r}.")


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
            if self.current.kind == "(":
                return self._call(token, depth)
            return self._node("indicator", token.text)
        if token.kind == "(":
            self._take()
            value = self._expression(depth + 1)
            self._expect(")")
            return value
        raise FormulaValidationError(
            f"Expected a number, indicator or '(' at position {token.position}."
        )

    def _call(self, token: _Token, depth: int) -> _Node:
        if token.text not in _FUNCTION_ARITY:
            raise FormulaValidationError(f"Unknown function {token.text!r}.")
        minimum, maximum = _FUNCTION_ARITY[token.text]
        self._expect("(")
        arguments = []
        if self.current.kind != ")":
            while True:
                if len(arguments) >= maximum:
                    raise FormulaValidationError(
                        f"{token.text} accepts at most {maximum} arguments."
                    )
                arguments.append(self._expression(depth + 1))
                if self.current.kind != ",":
                    break
                self._take()
        self._expect(")")
        if len(arguments) < minimum:
            raise FormulaValidationError(
                f"{token.text} requires at least {minimum} arguments."
            )
        return self._node("call", token.text, *arguments)


def _clamp(value: float, lower: float, upper: float) -> float:
    if lower > upper:
        raise FormulaEvaluationError("clamp lower bound must not exceed upper bound.")
    return min(upper, max(lower, value))


def _scale(value: float, worst: float, best: float) -> float:
    if worst == best:
        raise FormulaEvaluationError("scale worst and best must be different.")

    # Check endpoints before subtraction so out-of-range values cannot overflow.
    if worst < best:
        if value <= worst:
            return 0.0
        if value >= best:
            return 100.0
    else:
        if value >= worst:
            return 0.0
        if value <= best:
            return 100.0

    span = best - worst
    if not isfinite(span):
        # Opposite-sign finite extremes may overflow when subtracted.
        factor = max(abs(best), abs(worst))
        span = best / factor - worst / factor
        fraction = (value / factor - worst / factor) / span
    else:
        fraction = (value - worst) / span
    return _clamp(fraction * 100.0, 0.0, 100.0)


def _call_function(name: str, arguments: tuple[float, ...]) -> float:
    if name == "scale":
        result = _scale(*arguments)
    elif name == "clamp":
        result = _clamp(*arguments)
    elif name == "min":
        result = min(arguments)
    elif name == "max":
        result = max(arguments)
    else:
        raise FormulaEvaluationError("Unsupported function.")
    return _finite_number(result, f"{name} result", FormulaEvaluationError)


def _arithmetic(operator: str, left: float, right: float) -> float:
    if operator == "+":
        result = left + right
    elif operator == "-":
        result = left - right
    elif operator == "*":
        result = left * right
    elif operator == "/":
        if right == 0:
            raise FormulaEvaluationError("Division by zero.")
        result = left / right
    else:
        raise FormulaEvaluationError("Unsupported arithmetic operation.")
    return _finite_number(result, "Arithmetic result", FormulaEvaluationError)


def _evaluate(node: _Node, values: Mapping[str, float]) -> float:
    if node.kind == "number":
        return node.value
    if node.kind == "indicator":
        return values[node.value]
    if node.kind == "unary":
        operand = _evaluate(node.children[0], values)
        return operand if node.value == "+" else -operand
    if node.kind == "binary":
        left, right = (_evaluate(child, values) for child in node.children)
        return _arithmetic(node.value, left, right)
    if node.kind == "call":
        arguments = tuple(_evaluate(child, values) for child in node.children)
        return _call_function(node.value, arguments)
    raise FormulaEvaluationError("Unsupported expression.")


def _check_static(node: _Node) -> float | None:
    """Check constant subexpressions and statically knowable domain errors.

    None means this subexpression needs measurements; it is not a numeric zero.
    """
    if node.kind == "number":
        return node.value
    if node.kind == "indicator":
        return None

    arguments = tuple(_check_static(child) for child in node.children)
    if node.kind == "binary" and node.value == "/" and arguments[1] == 0:
        raise FormulaEvaluationError("Division by zero.")
    if node.kind == "call" and node.value in ("scale", "clamp"):
        lower, upper = arguments[1:]
        if lower is not None and upper is not None:
            if node.value == "scale" and lower == upper:
                raise FormulaEvaluationError("scale worst and best must be different.")
            if node.value == "clamp" and lower > upper:
                raise FormulaEvaluationError(
                    "clamp lower bound must not exceed upper bound."
                )
    if any(argument is None for argument in arguments):
        return None
    if node.kind == "unary":
        return arguments[0] if node.value == "+" else -arguments[0]
    if node.kind == "binary":
        return _arithmetic(node.value, *arguments)
    if node.kind == "call":
        return _call_function(node.value, arguments)
    raise FormulaValidationError("Unsupported expression.")


def _validated_tree(formula: str) -> tuple[_Node, frozenset[str]]:
    root = _Parser(formula).parse()
    indicators = set()
    pending = [root]
    while pending:
        node = pending.pop()
        if node.kind == "indicator":
            definition = INDICATOR_CATALOGUE.get(node.value)
            if definition is None or Scope.FLEET not in definition.scopes:
                raise FormulaValidationError(f"Unknown fleet indicator {node.value!r}.")
            indicators.add(node.value)
        pending.extend(reversed(node.children))
    try:
        _check_static(root)
    except FormulaEvaluationError as error:
        raise FormulaValidationError(str(error)) from None
    return root, frozenset(indicators)


def validate_formula(formula: str) -> frozenset[str]:
    """Validate a formula without measurements and return its indicator IDs.

    Criterion formulas use the fleet vector of the indicator catalogue.
    Syntax, names, function arities and constant domain errors are checked.
    Value-dependent errors are only knowable during evaluation.
    """
    _, indicators = _validated_tree(formula)
    return indicators


def _indicator_values(indicators: IndicatorValues | IndicatorSet) -> IndicatorValues:
    if isinstance(indicators, IndicatorSet):
        return indicators.fleet
    if isinstance(indicators, Mapping):
        return indicators
    raise FormulaEvaluationError("Indicator values must be a mapping or IndicatorSet.")


def evaluate_formula(formula: str, indicators: IndicatorValues | IndicatorSet) -> float:
    """Evaluate one validated criterion formula and clamp its score to [0, 100].

    Only measurements referenced by the formula are read. Unavailable and
    invalid measurements fail explicitly; no score is produced in that case.
    """
    root, required = _validated_tree(formula)
    source = _indicator_values(indicators)
    measurements = {}
    for indicator in sorted(required):
        value = source.get(indicator)
        if value is None:
            raise MissingIndicatorError(indicator)
        measurements[indicator] = _finite_number(
            value, f"Indicator {indicator!r}", FormulaEvaluationError
        )

    result = _finite_number(
        _evaluate(root, measurements), "Criterion score", FormulaEvaluationError
    )
    return _clamp(result, 0.0, 100.0)
