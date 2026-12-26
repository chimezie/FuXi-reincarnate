"""Functional math built-ins (``math:sum``, ``math:difference``, ...) in rule bodies.

FuXi used to evaluate only comparison built-ins (``math:lessThan`` and friends); a rule
that used ``(?a ?b) math:sum ?c`` derived nothing, silently. These tests state the
behaviour that should hold: the list-subject functional built-ins compute a value that
the rule's comparison filters (or an equality with a body variable) can use, inside
forward chaining. Windows over integer day numbers (hhra D105) are the motivating case.
Fixtures are synthetic.

Run: ``.venv/bin/python -m pytest test/test_functional_builtins.py -q``
"""

from __future__ import annotations

import subprocess
import sys
import textwrap

import pytest

PREFIXES = textwrap.dedent(
    """\
    @prefix ex: <http://example.org/> .
    @prefix math: <http://www.w3.org/2000/10/swap/math#> .
    """
)
CORE = "import sys; from fuxi.cli.core import main; main(sys.argv[1:])"


def derive(tmp_path, rules: str, facts: str) -> set[str]:
    """
    Run forward chaining through the real CLI; return the subject IRIs typed ex:Hit (a
    fresh process per call).
    """
    (tmp_path / "r.n3").write_text(PREFIXES + rules)
    (tmp_path / "f.n3").write_text(PREFIXES + facts)
    done = subprocess.run(
        [
            sys.executable,
            "-c",
            CORE,
            "--rules",
            str(tmp_path / "r.n3"),
            "--input-format",
            "n3",
            "--output",
            "nt",
            str(tmp_path / "f.n3"),
        ],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert done.returncode == 0, done.stderr[-800:]
    hit = "<http://example.org/Hit>"
    return {
        line.split()[0].strip("<>")
        for line in done.stdout.splitlines()
        if line.split()[1:3]
        == ["<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>", hit]
    }


def hits(*names):
    return {f"http://example.org/{n}" for n in names}


# Admission start 100; assessments on days 104 (in), 105 (in), 106 (out).
WINDOW_FACTS = """
ex:adm ex:start 100 .
ex:a104 ex:day 104 ; ex:of ex:adm .
ex:a105 ex:day 105 ; ex:of ex:adm .
ex:a106 ex:day 106 ; ex:of ex:adm .
"""


def test_sum_bound_then_compared(tmp_path):
    rule = (
        "{ ?x ex:day ?d ; ex:of ?a . ?a ex:start ?s . (?s 5) math:sum ?l . ?l "
        "math:notLessThan ?d } => "
        "{ ?x a ex:Hit } ."
    )
    assert derive(tmp_path, rule, WINDOW_FACTS) == hits("a104", "a105")


def test_difference_less_than_a_constant(tmp_path):
    rule = (
        "{ ?x ex:day ?d ; ex:of ?a . ?a ex:start ?s . (?d ?s) math:difference ?n . ?n "
        "math:lessThan 6 } => "
        "{ ?x a ex:Hit } ."
    )
    assert derive(tmp_path, rule, WINDOW_FACTS) == hits("a104", "a105")


def test_order_of_patterns_in_the_body_does_not_matter(tmp_path):
    rule = (
        "{ ?n math:lessThan 6 . (?d ?s) math:difference ?n . ?a ex:start ?s . ?x ex:of "
        "?a ; ex:day ?d } => "
        "{ ?x a ex:Hit } ."
    )
    assert derive(tmp_path, rule, WINDOW_FACTS) == hits("a104", "a105")


def test_product_and_nested_expression(tmp_path):
    # ((?d - ?s) * 2) is 8 for day 104, 10 for 105, 12 for 106: keep those below 11.
    rule = (
        "{ ?x ex:day ?d ; ex:of ?a . ?a ex:start ?s . (?d ?s) math:difference ?n . (?n "
        "2) math:product ?m . "
        "?m math:lessThan 11 } => { ?x a ex:Hit } ."
    )
    assert derive(tmp_path, rule, WINDOW_FACTS) == hits("a104", "a105")


def test_quotient_remainder_and_integer_quotient(tmp_path):
    facts = "ex:p ex:n 17 .\nex:q ex:n 18 .\n"
    rem = (
        "{ ?x ex:n ?n . (?n 5) math:remainder ?r . ?r math:equalTo 2 } => "
        "{ ?x a ex:Hit } ."
    )
    assert derive(tmp_path, rem, facts) == hits("p")
    iq = (
        "{ ?x ex:n ?n . (?n 5) math:integerQuotient ?r . ?r math:equalTo 3 } => "
        "{ ?x a ex:Hit } ."
    )
    assert derive(tmp_path, iq, facts) == hits("p", "q")
    q = (
        "{ ?x ex:n ?n . (?n 4) math:quotient ?r . ?r math:greaterThan 4.4 . ?r "
        "math:lessThan 4.6 } => "
        "{ ?x a ex:Hit } ."
    )
    assert derive(tmp_path, q, facts) == hits("q")


def test_result_equal_to_a_body_variable(tmp_path):
    # The result is also bound by a pattern, so it acts as an equality test.
    facts = "ex:u ex:a 2 ; ex:b 3 ; ex:c 5 .\nex:v ex:a 2 ; ex:b 3 ; ex:c 6 .\n"
    rule = (
        "{ ?x ex:a ?a ; ex:b ?b ; ex:c ?c . (?a ?b) math:sum ?c } => { ?x a ex:Hit } ."
    )
    assert derive(tmp_path, rule, facts) == hits("u")


def test_result_is_a_constant(tmp_path):
    facts = "ex:u ex:a 2 ; ex:b 3 .\nex:v ex:a 2 ; ex:b 4 .\n"
    rule = "{ ?x ex:a ?a ; ex:b ?b . (?a ?b) math:sum 5 } => { ?x a ex:Hit } ."
    assert derive(tmp_path, rule, facts) == hits("u")


def test_decimal_arguments(tmp_path):
    facts = "ex:u ex:a 1.5 ; ex:b 2.25 .\nex:v ex:a 1.5 ; ex:b 3.5 .\n"
    rule = (
        "{ ?x ex:a ?a ; ex:b ?b . (?a ?b) math:sum ?s . ?s math:lessThan 4 } => "
        "{ ?x a ex:Hit } ."
    )
    assert derive(tmp_path, rule, facts) == hits("u")


def test_rule_still_works_without_functional_builtins(tmp_path):
    rule = "{ ?x ex:day ?d . ?d math:lessThan 105 } => { ?x a ex:Hit } ."
    assert derive(tmp_path, rule, WINDOW_FACTS) == hits("a104")


def test_a_non_numeric_argument_derives_nothing_and_does_not_crash(tmp_path):
    facts = 'ex:u ex:a "text" ; ex:b 3 .\nex:v ex:a 2 ; ex:b 3 .\n'
    rule = (
        "{ ?x ex:a ?a ; ex:b ?b . (?a ?b) math:sum ?s . ?s math:equalTo 5 } => "
        "{ ?x a ex:Hit } ."
    )
    assert derive(tmp_path, rule, facts) == hits("v")


def test_result_used_in_the_head_is_refused_with_a_clear_error(tmp_path):
    rule = "{ ?x ex:day ?d . (?d 1) math:sum ?n } => { ?x ex:next ?n } ."
    (tmp_path / "r.n3").write_text(PREFIXES + rule)
    (tmp_path / "f.n3").write_text(PREFIXES + WINDOW_FACTS)
    done = subprocess.run(
        [
            sys.executable,
            "-c",
            CORE,
            "--rules",
            str(tmp_path / "r.n3"),
            "--input-format",
            "n3",
            str(tmp_path / "f.n3"),
        ],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert done.returncode != 0
    assert "math:sum" in done.stderr or "functional built-in" in done.stderr


def test_unused_result_is_refused(tmp_path):
    rule = "{ ?x ex:day ?d . (?d 1) math:sum ?n } => { ?x a ex:Hit } ."
    (tmp_path / "r.n3").write_text(PREFIXES + rule)
    (tmp_path / "f.n3").write_text(PREFIXES + WINDOW_FACTS)
    done = subprocess.run(
        [
            sys.executable,
            "-c",
            CORE,
            "--rules",
            str(tmp_path / "r.n3"),
            "--input-format",
            "n3",
            str(tmp_path / "f.n3"),
        ],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert done.returncode != 0
    assert "functional built-in" in done.stderr


@pytest.mark.parametrize(
    "name", ["sum", "difference", "product", "quotient", "integerQuotient", "remainder"]
)
def test_registered_functions(name):
    from rdflib import Namespace

    from fuxi.Rete.BuiltinPredicates import FUNCTIONS

    assert Namespace("http://www.w3.org/2000/10/swap/math#")[name] in FUNCTIONS
