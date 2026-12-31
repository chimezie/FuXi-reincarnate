"""Built-ins that a library outside FuXi defines, through ``additional_builtins`` and ``--builtins``.

A built-in is either a comparison, which tests two terms, or a ``Function``, which computes a value from a list of
terms. The definitions are given once, to ``horn_from_n3``. The rules then carry them into forward chaining, where a
network derives everything that follows from the facts, and into backward chaining, where a query derives only what it
needs. Each test asks for the same conclusions in both ways, because each way handles built-ins with code of its own.

Run: ``.venv/bin/python -m pytest test/test_builtin_extensions.py -q``
"""

from __future__ import annotations

from io import StringIO

from hypothesis import given
from hypothesis import strategies as st
import pytest
from rdflib import Graph, Literal, Namespace, Variable

from fuxi.cli.core import main
from fuxi.Horn.HornRules import horn_from_n3
from fuxi.Rete.BuiltinPredicates import MATH_NS, Function, math_filter
from fuxi.Rete.RuleStore import setup_rule_store
from fuxi.Rete.Util import generate_token_set
from fuxi.SPARQL.BackwardChainingStore import TopDownSPARQLEntailingStore

EX = Namespace("http://example.org/")
MY = Namespace("http://example.org/builtins#")
PREFIXES = f"@prefix ex: <{EX}> . @prefix my: <{MY}> . @prefix math: <{MATH_NS}> .\n"


@math_filter
def divisible_by(a, b):
    return a % b == 0


@math_filter
def less_than(a, b):
    return a < b


def within(subject, object_):
    """A comparison that reads the rule's constant once, when the rule is loaded."""
    limit = object_.toPython()
    return lambda value, _: value.toPython() <= limit


def plus(a, b):
    return Literal(a.toPython() + b.toPython())


BUILTINS = {
    MY.divisibleBy: divisible_by,
    MY.lessThan: less_than,
    MY.within: within,
    MY.plus: Function(plus, arity=2),
}


def ages(*numbers):
    """A fact for each number: ``ex:n7 ex:age 7``."""
    return "".join(f"ex:n{n} ex:age {n} .\n" for n in numbers)


def forward(rules, facts):
    """The subjects that the rules put in ``ex:hit``, found by deriving everything."""
    graph = Graph().parse(data=PREFIXES + facts, format="n3")
    _, _, network = setup_rule_store(make_network=True)
    for rule in horn_from_n3(StringIO(PREFIXES + rules), additional_builtins=BUILTINS):
        network.build_network_from_clause(rule)
    network.feed_facts_to_add(generate_token_set(graph))
    return {s.removeprefix(EX) for s in network.inferred_facts.subjects(EX.hit)}


def backward(rules, facts):
    """The same subjects, found by asking for them."""
    graph = Graph().parse(data=PREFIXES + facts, format="n3")
    store = TopDownSPARQLEntailingStore(
        graph.store,
        graph,
        idb=list(
            horn_from_n3(StringIO(PREFIXES + rules), additional_builtins=BUILTINS)
        ),
        derived_predicates=[EX.hit],
        ns_bindings={"ex": EX},
    )
    result = Graph(store).query("SELECT ?who { ?who ex:hit ?n }", initNs={"ex": EX})
    return {row[Variable("who")].removeprefix(EX) for row in result.bindings}


chaining = pytest.mark.parametrize("derive", [forward, backward])


@chaining
def test_a_comparison(derive):
    rule = "{ ?x ex:age ?n . ?n my:divisibleBy 3 } => { ?x ex:hit ?n } ."
    assert derive(rule, ages(5, 6, 9)) == {"n6", "n9"}


@chaining
def test_a_function_whose_result_is_compared(derive):
    rule = "{ ?x ex:age ?n . (?n 1) my:plus ?s . ?s my:divisibleBy 3 } => { ?x ex:hit ?n } ."
    assert derive(rule, ages(5, 6, 8)) == {"n5", "n8"}


@chaining
@pytest.mark.parametrize(
    "rule",
    [
        "{ ?x ex:age ?n ; ex:next ?m . (?n 1) my:plus ?m } => { ?x ex:hit ?n } .",
        "{ ?x ex:age ?n ; ex:next ?m . (?n 1) my:plus 6 } => { ?x ex:hit ?n } .",
    ],
    ids=["variable", "constant"],
)
def test_a_result_that_must_equal_another_term(derive, rule):
    """The equality test is one of FuXi's own, which backward chaining would otherwise turn into a SPARQL FILTER."""
    facts = ages(5, 7) + "ex:n5 ex:next 6 . ex:n7 ex:next 9 .\n"
    assert derive(rule, facts) == {"n5"}


@chaining
def test_each_rule_keeps_its_own_comparison(derive):
    """``my:within`` gives a different test for each constant, so the rules must not share one."""
    rules = (
        "{ ?x ex:age ?n . ?n my:within 3 } => { ?x ex:hit ?n } .\n"
        "{ ?x ex:size ?n . ?n my:within 30 } => { ?x ex:hit ?n } .\n"
    )
    facts = ages(2, 20) + "ex:big ex:size 20 . ex:huge ex:size 40 .\n"
    assert derive(rules, facts) == {"n2", "big"}


def test_the_command_line_loads_them(tmp_path, capsys):
    """``--builtins`` names a Python file whose ``ADDITIONAL_FILTERS`` holds both kinds of built-in."""
    rule = "{ ?x ex:age ?n . (?n 1) my:plus ?s . ?s my:divisibleBy 3 } => { ?x ex:hit ?n } ."
    files = {
        "facts.n3": PREFIXES + ages(5, 6, 8),
        "rules.n3": PREFIXES + rule,
        "mine.py": (
            "from rdflib import Literal, Namespace\n"
            "from fuxi.Rete.BuiltinPredicates import Function, math_filter\n"
            f"MY = Namespace({str(MY)!r})\n"
            "ADDITIONAL_FILTERS = {\n"
            "    MY.divisibleBy: math_filter(lambda a, b: a % b == 0),\n"
            "    MY.plus: Function(lambda a, b: Literal(a.toPython() + b.toPython()), arity=2),\n"
            "}\n"
        ),
    }
    for name, text in files.items():
        (tmp_path / name).write_text(text)
    options = [f"--builtins={tmp_path / 'mine.py'}", f"--rules={tmp_path / 'rules.n3'}"]
    main(["--input-format=n3", "--output=nt", *options, str(tmp_path / "facts.n3")])
    found = Graph().parse(data=capsys.readouterr().out, format="nt")
    assert set(found.subjects(EX.hit)) == {EX.n5, EX.n8}


@given(st.lists(st.integers(), max_size=6), st.integers(), st.integers())
def test_custom_built_ins_agree_with_the_same_ones_in_fuxi(numbers, term, limit):
    """``my:plus`` and ``my:lessThan`` must mean what ``math:sum`` and ``math:lessThan`` do."""
    facts = "".join(f"ex:i{i} ex:age {n} .\n" for i, n in enumerate(numbers))
    rule = "{{ ?x ex:age ?n . (?n {term}) {plus} ?s . ?s {less} {limit} }} => {{ ?x ex:hit ?n }} ."
    custom = rule.format(term=term, limit=limit, plus="my:plus", less="my:lessThan")
    fuxis = rule.format(term=term, limit=limit, plus="math:sum", less="math:lessThan")
    assert forward(custom, facts) == backward(custom, facts) == forward(fuxis, facts)
