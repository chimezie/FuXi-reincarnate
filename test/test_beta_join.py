"""
Regression tests for joins that feed the right side of another join (issue #16).

``BetaNode.propagate`` must join a new match from the right with each left match that
has the same key, one at a time. It used to merge every match found so far into one,
which mixed their values and let a rule fire with one of its patterns unmatched. These
tests cover forward chaining; ``test_bfp_service_defects.py`` covers backward
chaining, where an open goal returned every combination of its variables.

In both rule sets, the first rule creates the network's node for ``?s ?p ?o``. The
second rule reuses it, so its last two patterns become a join that feeds the right
side of another one.

Run: ``uv run pytest test/test_beta_join.py -q``
"""

from __future__ import annotations

from io import StringIO
import itertools

from rdflib import RDF, Namespace

from fuxi.Horn.HornRules import horn_from_n3
from fuxi.Rete.AlphaNode import ReteToken
from fuxi.Rete.RuleStore import setup_rule_store

EX = Namespace("http://example.org/")
PREFIX = "@prefix ex: <http://example.org/> .\n"
SYMMETRIC_RULE = "{ ?p a ex:Sym . ?s ?p ?o } => { ?o ?p ?s } .\n"
TRANSITIVE_RULES = SYMMETRIC_RULE + (
    "{ ?p a ex:Trans . ?s ?p ?o . ?s2 ?p ?s } => { ?s2 ?p ?o } ."
)
RANK_RULES = SYMMETRIC_RULE + (
    "{ ?p ex:source ?k . ?k ex:rank ?r . ?s ?p ?o . ?s2 ?p ?s } => { ?k ex:out ?r } ."
)
KNOWS_FACTS = [(EX.a, EX.knows, EX.b), (EX.c, EX.knows, EX.a)]


def closure(rules, facts):
    """
    Forward-chain facts through rules, and return the set of inferred triples.

    rules: N3 rule text, without the ``ex:`` prefix declaration.
    facts: triples, fed in the order given, because the defect depended on it.
    """
    _, _, network = setup_rule_store(make_network=True)
    for rule in horn_from_n3(StringIO(PREFIX + rules)):
        network.build_network_from_clause(rule)
    network.feed_facts_to_add([ReteToken(fact) for fact in facts])
    return set(network.inferred_facts)


def test_transitive_rule_is_not_applied_to_a_non_transitive_property():
    """
    Regression test for #16, example 2: a rule needs a match for every pattern.

    Only ``ex:ancestor`` is transitive, so nothing follows about ``ex:knows``, whatever
    the order of the facts.
    """
    facts = [(EX.ancestor, RDF.type, EX.Trans), *KNOWS_FACTS]
    for order in itertools.permutations(facts):
        assert closure(TRANSITIVE_RULES, order) == set(), order


def test_transitive_rule_is_complete_in_every_fact_order():
    """Control for #16: when ``ex:knows`` is transitive, the triple is derived."""
    facts = [(EX.knows, RDF.type, EX.Trans), *KNOWS_FACTS]
    for order in itertools.permutations(facts):
        assert (EX.c, EX.knows, EX.b) in closure(TRANSITIVE_RULES, order), order


def test_left_matches_with_the_same_key_stay_apart():
    """
    Regression test for #16: two left matches that share a key are not merged.

    ``ex:link`` has two sources, each with its own rank. Merging them would also pair
    each source with the other's rank.
    """
    facts = [
        (EX.link, EX.source, EX.k1),
        (EX.link, EX.source, EX.k2),
        (EX.k1, EX.rank, EX.r1),
        (EX.k2, EX.rank, EX.r2),
        (EX.a, EX.link, EX.b),
        (EX.c, EX.link, EX.a),
    ]
    assert closure(RANK_RULES, facts) == {
        (EX.k1, EX.out, EX.r1),
        (EX.k2, EX.out, EX.r2),
    }
