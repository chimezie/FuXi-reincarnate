# -*- coding: utf-8 -*-
# flake8: noqa
"""
See: http://www.w3.org/2000/10/swap/doc/CwmBuiltins
"""

import operator
import unittest
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from functools import reduce, partial, wraps
from io import StringIO
from typing import Callable, Any
from re import search

from rdflib.graph import Graph
from rdflib.util import first
from rdflib import Namespace, Variable, Literal, URIRef
from rdflib.term import Identifier

STRING_NS = Namespace("http://www.w3.org/2000/10/swap/string#")
LOG_NS = Namespace("http://www.w3.org/2000/10/swap/log#")
MATH_NS = Namespace("http://www.w3.org/2000/10/swap/math#")
EULER_NS = Namespace("http://eulersharp.sourceforge.net/2003/03swap/owl-rules#")
# FuXi's own: swap/cwm has no built-in that adds days to a date
DATE_NS = Namespace("http://metacognition.info/ontologies/DateBuiltins#")


def LogNotEqualTo(subject, object_):
    """
    Equality in this sense is actually the same URI.
    """

    def func(s, o):
        return s != o

    return func


def LogEqualTo(subject, object_):
    """
    True if the subject and object are the same RDF node (symbol or literal).
    """

    def func(s, o):
        return s == o

    return func


class FunctionalBuiltinError(ValueError):
    """A functional built-in is used in a way FuXi cannot evaluate (result in a rule head, or never used)."""


class Expression(Identifier):
    """
    A computed term: a functional built-in (``math:sum`` ...) applied to arguments that are variables, literals or other
    expressions. It stands where a comparison built-in expects a value, and is evaluated against a binding when the
    filter runs. It is an rdflib ``Identifier`` (a ``str``) so the places that hash, sort or print rule terms still work.
    """

    def __new__(cls, function, args, definition=None):
        text = "%s(%s)" % (function, ", ".join(str(a) for a in args))
        return super().__new__(cls, text)

    def __init__(self, function, args, definition=None):
        self.function = function  # the built-in's predicate URI, e.g. math:sum
        self.args = tuple(args)
        # The `Function` that computes the value. A rule carries it, so nothing has to look a custom one up again.
        self.definition = FUNCTIONS[function] if definition is None else definition

    def __getnewargs__(self):  # copying needs the arguments of __new__
        return self.function, self.args, self.definition

    @property
    def arguments(self):
        """
        Every leaf term of this expression, in order: variables and literals. A nested expression is replaced by its own
        leaf terms, so ``math:product(math:sum(?a, 1), ?b)`` gives ``[?a, 1, ?b]``.
        """
        return [
            leaf
            for arg in self.args
            for leaf in (arg.arguments if isinstance(arg, Expression) else [arg])
        ]

    @property
    def variables(self):
        found = []
        for arg in self.args:
            if isinstance(arg, Variable):
                found.append(arg)
            elif isinstance(arg, Expression):
                found.extend(arg.variables)
        return found

    def map_terms(self, mapping):
        """Return a copy with every variable that ``mapping`` names replaced (recursing into nested expressions)."""
        return Expression(
            self.function,
            [
                arg.map_terms(mapping)
                if isinstance(arg, Expression)
                else mapping.get(arg, arg)
                if isinstance(arg, Variable)
                else arg
                for arg in self.args
            ],
            self.definition,
        )

    def evaluate(self, binding):
        """The RDF term this expression denotes under ``binding``, or None when an argument is unbound or unusable."""
        values = [resolve(arg, binding) for arg in self.args]
        if any(value is None for value in values):
            return None
        result = self.definition.compute(*values)
        if result is not None and not isinstance(result, Identifier):
            raise TypeError(
                f"{self.function} must return an RDF term or None, not {type(result).__name__}"
            )
        return result


def resolve(term, binding):
    """The value of a rule term under ``binding``: a variable's binding, an expression's value, or the term itself."""
    if isinstance(term, Variable):
        return binding.get(term)
    if isinstance(term, Expression):
        return term.evaluate(binding)
    return term


def term_variables(term):
    """The variables a built-in argument mentions: itself if a variable, those inside it if an expression."""
    if isinstance(term, Variable):
        return [term]
    if isinstance(term, Expression):
        return term.variables
    return []


def _add_days(day, count):
    """
    The calendar date ``count`` days after ``day`` (before it when ``count`` is negative), with the datatype of ``day``.

    day: a Literal whose text is an ISO 8601 date, ``YYYY-MM-DD``; a plain string and an ``xsd:date`` both work.
    count: an integer Literal.

    Returns None, so the rule simply does not apply, when either is anything else or the result is out of range.
    """
    if not isinstance(day, Literal) or not isinstance(count, Literal):
        return None
    days = count.toPython()
    if not isinstance(days, int) or isinstance(days, bool):
        return None
    try:
        start = date.fromisoformat(str(day))
        if start.isoformat() != str(day):  # another ISO form, such as 20260105
            return None
        result = start + timedelta(days=days)
    except (ValueError, OverflowError):
        return None
    return Literal(result.isoformat(), datatype=day.datatype)


@dataclass(frozen=True)
class Function:
    """
    A functional built-in: one that computes a value from a list of arguments, as in ``(?a ?b) math:sum ?c``.

    To add one, map its predicate URI to a ``Function`` in the ``additional_builtins`` argument of ``horn_from_n3``.

    compute: called with one RDF term for each argument. Returns an RDF term, or None if the rule should not apply.
    arity: the number of arguments, or None for any number of at least two.
    equal_to: the comparison built-in to use where the rule also binds the result, or gives it as a constant. The
        default, ``log:equalTo``, needs the very same RDF term, so ``1`` and ``1.0`` differ.
    """

    compute: Callable[..., Identifier | None]
    arity: int | None = None
    equal_to: URIRef = LOG_NS.equalTo


def _numeric(op):
    """Turn `op`, which takes a list of Python numbers, into the `compute` of a `Function` over numeric Literals."""

    def compute(*terms):
        values = [t.toPython() if isinstance(t, Literal) else None for t in terms]
        if any(
            isinstance(v, bool) or not isinstance(v, (int, float, Decimal))
            for v in values
        ):
            return None
        if any(
            isinstance(v, float) for v in values
        ):  # Decimal and float do not mix in Python arithmetic
            values = [float(v) for v in values]
        try:
            return Literal(op(values))
        except (
            ArithmeticError,
            ValueError,
        ):  # e.g. division by zero: the rule simply does not apply
            return None

    return compute


def _math_function(op, arity=None):
    return Function(_numeric(op), arity, equal_to=MATH_NS.equalTo)


def _fold(op):
    return lambda values: reduce(op, values)


def _quotient(values):
    a, b = values
    if isinstance(a, int) and isinstance(b, int) and a % b == 0:
        return a // b
    return a / b


# The functional built-ins that FuXi provides. The math ones have the names that swap/cwm gives them
# (http://www.w3.org/2000/10/swap/doc/CwmBuiltins).
FUNCTIONS = {
    MATH_NS.sum: _math_function(_fold(operator.add)),
    MATH_NS.difference: _math_function(_fold(operator.sub), 2),
    MATH_NS.product: _math_function(_fold(operator.mul)),
    MATH_NS.quotient: _math_function(_quotient, 2),
    MATH_NS.integerQuotient: _math_function(
        lambda values: int(values[0] // values[1]), 2
    ),
    MATH_NS.remainder: _math_function(lambda values: values[0] % values[1], 2),
    # Compared by text, so that a plain string and an xsd:date can be the same day
    DATE_NS.addDays: Function(_add_days, 2, equal_to=STRING_NS.equalIgnoringCase),
}


@dataclass(frozen=True)
class FilterKind:
    """What a family of literal filters accepts, how it unwraps a Literal, and which rule terms wait for evaluation."""

    name: str
    accepts: Callable[[Literal], bool]
    value: Callable[[Literal], Any]
    deferred: tuple[type, ...]


# The two families: module constants, each a FilterKind
NUMERIC = FilterKind(
    name="math",
    accepts=lambda literal: isinstance(literal.toPython(), (int, float, Decimal)),
    value=Literal.toPython,  # "2"^^xsd:integer -> 2, so the predicate compares Python numbers
    deferred=(
        Variable,
        Expression,
    ),  # an Expression (functional built-in) is computed only at evaluation
)
STRING = FilterKind(
    name="string",
    accepts=lambda literal: (
        True
    ),  # any Literal: cwm's string: built-ins work on the lexical form
    value=str,  # Literal("abc") -> 'abc', so the predicate compares Python strings
    deferred=(
        Variable,
        Expression,
    ),  # date:addDays gives a date, which the string: built-ins compare
)


def _check_operands(kind, builtin, terms):
    """
    Assert that every term is a `Literal` this family accepts. Shared by the parse-time and evaluation-time checks
    (it replaces the loops in `_comparator` and `_math_term_checks`).

    kind: the `FilterKind` whose `accepts` decides.
    builtin: the predicate's name, for the error message.
    terms: the terms to check.
    """
    for term in terms:
        assert isinstance(term, Literal) and kind.accepts(term), (
            f"{builtin} can only be used with {kind.name} Literals ({term})"
        )


def _compare(kind, compare, l, r):
    """
    Evaluate a filter: check both operands, unwrap them, and apply the predicate (replaces `_comparator`). It is
    stored as `partial(_compare, kind, compare)`, so the rule engine calls it as `func(lhs, rhs)`.

    kind: the `FilterKind` that checks and unwraps the operands.
    compare: the predicate, `compare(a, b) -> bool` over unwrapped values.
    l, r: the bound `Literal` operands (the subject and object of the built-in).
    """
    _check_operands(kind, compare.__name__, (l, r))
    return compare(kind.value(l), kind.value(r))


def literal_filter(kind, compare):
    """
    Turn a predicate over Python values into a `FILTERS` factory for one family (replaces `math_filter`). Used as a
    decorator through its partials, `math_filter` and `string_filter`.

    kind: the family (`NUMERIC` or `STRING`).
    compare: the predicate being decorated, `compare(a, b) -> bool`.

    Returns `factory(a, b)`, which the rule store calls while parsing.
    """

    @wraps(compare)
    def factory(a, b):  # parse time: check only the constants
        """
        Check the rule's constant terms, skipping those in `kind.deferred` (replaces `_math_term_checks`), and return
        the evaluation function.

        a, b: the built-in's subject and object, as written in the rule (constants, variables or expressions).
        """
        _check_operands(
            kind,
            compare.__name__,
            [t for t in (a, b) if not isinstance(t, kind.deferred)],
        )
        return partial(_compare, kind, compare)  # evaluation time

    return factory


math_filter = partial(literal_filter, NUMERIC)
string_filter = partial(literal_filter, STRING)


@math_filter
def MathEqualTo(a, b):
    return a == b


@math_filter
def MathGreaterThan(a, b):
    return a > b


@math_filter
def MathLessThan(a, b):
    return a < b


@math_filter
def MathNotEqualTo(a, b):
    return a != b


@math_filter
def MathNotGreaterThan(a, b):
    return a <= b


@math_filter
def MathNotLessThan(a, b):
    return a >= b


@string_filter
def StringStartsWith(a, b):
    return a.startswith(b)


@string_filter
def StringEndsWith(a, b):
    return a.endswith(b)


@string_filter
def StringContainsIgnoringCase(a, b):
    return b.lower() in a.lower()


@string_filter
def StringNotEqualIgnoringCase(a, b):
    return a.lower() != b.lower()


@string_filter
def StringEqualIgnoringCase(a, b):
    return str(a).lower() == str(b).lower()


@string_filter
def StringNotGreaterThan(a, b):
    return a <= b


@string_filter
def StringNotLessThan(a, b):
    return a >= b


@string_filter
def StringMatches(a, b):
    return search(b, a)


@string_filter
def StringNotMatches(a, b):
    return not search(b, a)


@string_filter
def StringContains(a, b):
    return b in a


@string_filter
def StringGreaterThan(a, b):
    return str(a) > str(b)


@string_filter
def StringLessThan(a, b):
    return str(a) < str(b)


FILTERS = {
    LOG_NS.equalTo: LogEqualTo,
    LOG_NS.notEqualTo: LogNotEqualTo,
    MATH_NS.equalTo: MathEqualTo,
    MATH_NS.greaterThan: MathGreaterThan,
    MATH_NS.lessThan: MathLessThan,
    MATH_NS.notEqualTo: MathNotEqualTo,
    MATH_NS.notGreaterThan: MathNotGreaterThan,
    MATH_NS.notLessThan: MathNotLessThan,
    STRING_NS.contains: StringContains,
    STRING_NS.containsIgnoringCase: StringContainsIgnoringCase,
    STRING_NS.endsWith: StringEndsWith,
    STRING_NS.equalIgnoringCase: StringEqualIgnoringCase,
    STRING_NS.greaterThan: StringGreaterThan,
    STRING_NS.lessThan: StringLessThan,
    STRING_NS.matches: StringMatches,
    STRING_NS.notEqualIgnoringCase: StringNotEqualIgnoringCase,
    STRING_NS.notGreaterThan: StringNotGreaterThan,
    STRING_NS.notLessThan: StringNotLessThan,
    STRING_NS.notMatches: StringNotMatches,
    STRING_NS.startsWith: StringStartsWith,
}


testN3 = """
@prefix rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix : <http://test/> .
@prefix math: <http://www.w3.org/2000/10/swap/math#> .
{ ?NODE rdf:value ?VAL. ?VAL math:greaterThan 2} => {?NODE :pred1 ?VAL}.
_:foo rdf:value 1;
      rdf:value 2;
      rdf:value 3.
"""


class NonEqualityPredicatesTestSuite(unittest.TestCase):
    def setUp(self):
        from fuxi.Rete.RuleStore import N3RuleStore
        from fuxi.Rete import ReteNetwork
        from fuxi.Rete.Util import generate_token_set

        self.testGraph = Graph()
        self.ruleStore = N3RuleStore()
        self.ruleGraph = Graph(self.ruleStore)
        self.ruleGraph.parse(StringIO(testN3), format="n3")
        self.testGraph.parse(StringIO(testN3), format="n3")
        self.closureDeltaGraph = Graph()
        self.network = ReteNetwork(
            self.ruleStore,
            initial_working_memory=generate_token_set(self.testGraph),
            inferred_target=self.closureDeltaGraph,
            ns_map={},
        )

    def testParseBuiltIns(self):
        # from fuxi.Rete.RuleStore import N3Builtin
        from fuxi.Rete.AlphaNode import BuiltInAlphaNode

        self.failUnless(self.ruleStore.rules > 0, "No rules parsed out from N3.")
        for alphaNode in self.network.alpha_nodes:
            if isinstance(alphaNode, BuiltInAlphaNode):
                self.failUnless(
                    alphaNode.n3builtin.uri == MATH_NS.greaterThan,
                    "Unable to find math:greaterThan func",
                )

    def testEvaluateBuiltIns(self):
        # from fuxi.Rete.RuleStore import N3Builtin
        # from fuxi.Rete.AlphaNode import BuiltInAlphaNode
        self.failUnless(
            first(
                self.closureDeltaGraph.triples(
                    (None, URIRef("http://test/pred1"), Literal(3))
                )
            ),
            "Missing inferred :pred1 assertions",
        )


if __name__ == "__main__":
    unittest.main()

# from fuxi.Rete.BuiltinPredicates import EULER_NS
# from fuxi.Rete.BuiltinPredicates import LOG_NS
# from fuxi.Rete.BuiltinPredicates import MATH_NS
# from fuxi.Rete.BuiltinPredicates import STRING_NS

# from fuxi.Rete.BuiltinPredicates import FUNCTIONS
# from fuxi.Rete.BuiltinPredicates import FILTERS

# from fuxi.Rete.BuiltinPredicates import LogEqualTo
# from fuxi.Rete.BuiltinPredicates import LogNotEqualTo
# from fuxi.Rete.BuiltinPredicates import MathEqualTo
# from fuxi.Rete.BuiltinPredicates import MathGreaterThan
# from fuxi.Rete.BuiltinPredicates import MathLessThan
# from fuxi.Rete.BuiltinPredicates import MathNotLessThan
# from fuxi.Rete.BuiltinPredicates import StringContains
# from fuxi.Rete.BuiltinPredicates import StringEqualIgnoringCase
# from fuxi.Rete.BuiltinPredicates import StringGreaterThan
# from fuxi.Rete.BuiltinPredicates import StringLessThan
