"""
Regression tests for telling one fact from another in forward chaining (issue #20).

FuXi wraps each fact in a ``ReteToken`` and keeps these objects in Python sets. They
must be compared by their RDF terms. When they were compared by the text of those terms,
the string ``"1"`` and the integer ``1`` counted as one fact, and an answer was lost.

Run: ``uv run pytest test/test_token_identity.py -q``
"""

from __future__ import annotations

from io import StringIO
import logging

import pytest
from rdflib import RDF, Literal, Namespace, Variable

from fuxi.Horn.HornRules import horn_from_n3
from fuxi.Rete.AlphaNode import AlphaNode, ReteToken
from fuxi.Rete.BetaNode import PartialInstantiation
from fuxi.Rete.RuleStore import setup_rule_store

EX = Namespace("http://example.org/")
PREFIX = "@prefix ex: <http://example.org/> .\n"


def closure(rule, tokens):
    """
    Forward-chain facts through one rule, and return the set of inferred triples.

    rule: N3 rule text, without the ``ex:`` prefix declaration.
    tokens: the ``ReteToken`` objects to feed to the rule, as a list or a set.
    """
    _, _, network = setup_rule_store(make_network=True)
    for clause in horn_from_n3(StringIO(PREFIX + rule)):
        network.build_network_from_clause(clause)
    network.feed_facts_to_add(tokens)
    return set(network.inferred_facts)


@pytest.mark.parametrize(
    ("first", "second"),
    [
        pytest.param(Literal("1"), Literal(1), id="datatype"),
        pytest.param(Literal("chat"), Literal("chat", lang="fr"), id="language"),
        pytest.param(EX.b, Literal(str(EX.b)), id="IRI-and-string"),
    ],
)
def test_values_with_the_same_text_are_both_derived(first, second):
    """Regression test for #20: a set of facts, as ``fuxi.core`` uses, keeps both."""
    tokens = {ReteToken((EX.a, EX.v, first)), ReteToken((EX.a, EX.v, second))}
    inferred = closure("{ ?x ex:v ?v } => { ?x ex:w ?v } .", tokens)
    assert inferred == {(EX.a, EX.w, first), (EX.a, EX.w, second)}


def test_a_join_keeps_both_values():
    """Regression test for #20: a join remembers both values while it waits."""
    facts = [
        (EX.a, EX.v, Literal("1")),
        (EX.a, EX.v, Literal(1)),
        (EX.a, RDF.type, EX.C),
    ]
    inferred = closure(
        "{ ?x a ex:C . ?x ex:v ?v } => { ?x ex:w ?v } .", [ReteToken(f) for f in facts]
    )
    assert inferred == {(EX.a, EX.w, Literal("1")), (EX.a, EX.w, Literal(1))}


def test_one_fact_can_match_two_patterns_of_a_rule():
    """
    Control for #20: a fact that matches two patterns counts once for each pattern.

    The two matches hold the same fact but bind different variables, so comparing only
    the fact's terms would drop one of them, and lose the answer.
    """
    rule = "{ ?x ex:knows ?y . ?y ex:knows ?z } => { ?x ex:reaches ?z } ."
    inferred = closure(rule, [ReteToken((EX.a, EX.knows, EX.a))])
    assert inferred == {(EX.a, EX.reaches, EX.a)}


def test_matching_a_fact_logs_no_invalid_uri_warning(caplog):
    """Regression test for #20: hashing no longer builds a URI out of a fact's text."""
    pattern = AlphaNode((Variable("X"), EX.label, Variable("Y")))
    with caplog.at_level(logging.WARNING):
        ReteToken((EX.s, EX.label, Literal("two words"))).bind_variables(pattern)
    assert "valid URI" not in caplog.text


def test_a_token_can_be_compared_with_another_type():
    """Comparing a token with another type gives "not equal", not an error."""
    assert ReteToken((EX.a, EX.p, EX.b)) != "a string"


def test_different_groups_of_facts_with_the_same_hash_are_not_equal():
    """Equal hashes do not make two ``PartialInstantiation`` objects equal."""
    pattern = AlphaNode((Variable("X"), EX.v, Variable("Y")))
    first, second = (
        PartialInstantiation([ReteToken((EX.a, EX.v, value)).bind_variables(pattern)])
        for value in (EX.b, EX.c)
    )
    second.hash = first.hash  # stands in for a chance collision
    assert first != second
