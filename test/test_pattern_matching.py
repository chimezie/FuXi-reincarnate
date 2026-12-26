"""
Regression tests for matching one fact against one rule pattern (issue #18).

FuXi finds the patterns that a fact might match with a quick lookup by text.
``AlphaNode.activate`` must then check that the fact really matches, before the rule can
use it. Without that check, a constant matched any term with the same text, and a
variable used twice in a pattern matched two different terms.

Run: ``uv run pytest test/test_pattern_matching.py -q``
"""

from __future__ import annotations

from io import StringIO

import pytest
from rdflib import RDF, Literal, Namespace

from fuxi.Horn.HornRules import horn_from_n3
from fuxi.Rete.AlphaNode import ReteToken
from fuxi.Rete.RuleStore import setup_rule_store

EX = Namespace("http://example.org/")
PREFIX = "@prefix ex: <http://example.org/> .\n"
CLASS_RULE = "{ ?x a ex:C } => { ?x a ex:Match } ."
AGE_RULE = "{ ?x ex:age 1 } => { ?x a ex:Match } ."
LABEL_RULE = '{ ?x ex:label "chat" } => { ?x a ex:Match } .'
REFLEXIVE_RULE = "{ ?x ex:likes ?x } => { ?x a ex:Match } ."


def closure(rule, fact):
    """
    Forward-chain one fact through one rule, and return the set of inferred triples.

    rule: N3 rule text, without the ``ex:`` prefix declaration.
    fact: the triple to feed to the rule.
    """
    _, _, network = setup_rule_store(make_network=True)
    for clause in horn_from_n3(StringIO(PREFIX + rule)):
        network.build_network_from_clause(clause)
    network.feed_facts_to_add([ReteToken(fact)])
    return set(network.inferred_facts)


@pytest.mark.parametrize(
    ("rule", "fact"),
    [
        pytest.param(
            CLASS_RULE, (EX.a, RDF.type, Literal(str(EX.C))), id="IRI-vs-string"
        ),
        pytest.param(AGE_RULE, (EX.a, EX.age, Literal("1")), id="integer-vs-string"),
        pytest.param(
            LABEL_RULE, (EX.a, EX.label, Literal("chat", lang="fr")), id="plain-vs-lang"
        ),
    ],
)
def test_a_constant_does_not_match_a_different_term_with_the_same_text(rule, fact):
    """Regression test for #18, example 1: constants are compared as RDF terms."""
    assert closure(rule, fact) == set()


@pytest.mark.parametrize(
    ("rule", "fact"),
    [
        pytest.param(CLASS_RULE, (EX.a, RDF.type, EX.C), id="IRI"),
        pytest.param(AGE_RULE, (EX.a, EX.age, Literal(1)), id="integer"),
        pytest.param(LABEL_RULE, (EX.a, EX.label, Literal("chat")), id="plain"),
    ],
)
def test_a_constant_matches_the_same_term(rule, fact):
    """Control for #18: a fact with exactly the constant's term still matches."""
    assert closure(rule, fact) == {(EX.a, RDF.type, EX.Match)}


def test_a_repeated_variable_does_not_match_two_different_terms():
    """Regression test for #18, example 2: both uses of ``?x`` must be the same."""
    assert closure(REFLEXIVE_RULE, (EX.a, EX.likes, EX.b)) == set()


def test_a_repeated_variable_matches_the_same_term_twice():
    """Control for #18: a fact with the same term in both positions still matches."""
    match = {(EX.a, RDF.type, EX.Match)}
    assert closure(REFLEXIVE_RULE, (EX.a, EX.likes, EX.a)) == match
