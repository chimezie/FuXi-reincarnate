"""Regression tests for the functional and filter built-ins (#12)

The functional math built-ins (``(?a ?b) math:sum ?c`` and the others in ``FUNCTIONS``)
are compiled at parse time by ``RuleStore._compile_functional_builtins`` into
``Expression`` terms inside the comparison filters of the rule body;
``BetaNode.propagate`` evaluates them from the current binding
(``BuiltinPredicates.resolve``). Built-ins are filters over bindings, never join nodes
that bind a new variable.

Run: ``uv run --active python -m pytest test/test_functional_builtin_issues.py -q``
"""

import re
import subprocess
import sys

import pytest

PREFIXES = (
    "@prefix ex: <http://example.org/> .\n"
    "@prefix math: <http://www.w3.org/2000/10/swap/math#> .\n"
    "@prefix string: <http://www.w3.org/2000/10/swap/string#> .\n"
    "@prefix log: <http://www.w3.org/2000/10/swap/log#> .\n"
)
CORE = "import sys; from fuxi.cli.core import main; main(sys.argv[1:])"
PROOF = "import sys; from fuxi.cli.proof import main; main(sys.argv[1:])"
HIT = "<http://example.org/Hit>"
FACTS = 'ex:u ex:a 2 ; ex:t "abc" ; ex:s 100 .\nex:v ex:a 9 ; ex:t "xyz" ; ex:s 100 .\n'


def run(
    tmp_path, rules: str, facts: str = FACTS, runner: str = CORE, extra: tuple = ()
):
    """
    Run a FuXi command in a fresh interpreter so a crash cannot take the test process
    with it.
    """
    (tmp_path / "r.n3").write_text(PREFIXES + rules)
    (tmp_path / "f.n3").write_text(PREFIXES + facts)
    cmd = [
        sys.executable,
        "-c",
        runner,
        "--rules",
        str(tmp_path / "r.n3"),
        "--input-format",
        "n3",
        *extra,
    ]
    if runner == CORE:
        cmd += ["--output", "nt"]
    return subprocess.run(
        [*cmd, str(tmp_path / "f.n3")],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def subjects(stdout: str, predicate: str, obj: str) -> set[str]:
    return {
        ln.split()[0]
        for ln in stdout.splitlines()
        if ln.split()[1:3] == [predicate, obj]
    }


def refusal(r: subprocess.CompletedProcess) -> str:
    """
    The error a refused rule ends with: the last line of stderr, or '' if the command
    succeeded. r: its result.
    """
    return r.stderr.strip().splitlines()[-1] if r.returncode else ""


TYPE = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"


def test_control_list_subject_functional_builtin_in_forward_chaining(tmp_path):
    """
    The list-subject form for forward chaining: with `(?a 5) math:sum ?l . ?l
    math:lessThan 10`, `ex:u` (`ex:a 2`) is derived and `ex:v` (`ex:a 9`) is not.
    """
    r = run(
        tmp_path,
        "{ ?x ex:a ?a . (?a 5) math:sum ?l . ?l math:lessThan 10 } => "
        "{ ?x a ex:Hit } .",
    )
    assert r.returncode == 0 and subjects(r.stdout, TYPE, HIT) == {
        "<http://example.org/u>"
    }


def test_functional_builtin_result_in_the_head_is_refused(tmp_path):
    """
    Regression test for #12, item 1: a computed value used in the rule head (`(?a 1)
    math:sum ?n` with `?n` in the head) is refused with an error that mentions the rule
    head, instead of "never compared".
    """
    r = run(tmp_path, "{ ?x ex:a ?a . (?a 1) math:sum ?n } => { ?x ex:next ?n } .")
    assert "rule head" in refusal(r)


def test_reversed_functional_builtin_form_is_refused(tmp_path):
    """
    Regression test for #12, item 2: a functional built-in without a list subject (`?n
    math:sum (?a 1)`) is refused with an error that names it, instead of silently
    matching nothing.
    """
    r = run(
        tmp_path,
        "{ ?x ex:a ?a . ?n math:sum (?a 1) . ?n math:equalTo 3 } => { ?x a ex:Hit } .",
    )
    assert re.search("math[:#]sum", refusal(r))


@pytest.mark.parametrize(
    "body, builtin",
    [
        ("?x ex:a ?a . (?a 1) math:negation ?n . ?n math:lessThan 0", "negation"),
        (
            '?x ex:t ?t . (?t "z") string:concatenation ?n . ?n string:contains "z"',
            "concatenation",
        ),
        ('?x ex:t ?t . ?t log:includes "b"', "includes"),
    ],
)
def test_unimplemented_builtin_is_reported(tmp_path, body, builtin):
    """
    Regression test for #12, item 3: a rule body that uses a `math:`, `string:` or
    `log:` built-in FuXi does not implement is refused with an error that names it,
    instead of silently matching nothing.

    body: the rule body.
    builtin: the local name of the unsupported built-in, which the error must contain.
    """
    r = run(tmp_path, f"{{ {body} }} => {{ ?x a ex:Hit }} .")
    assert builtin in refusal(r)


@pytest.mark.parametrize("predicate", ["math:negation", "math:sum", "log:includes"])
def test_control_builtin_predicate_in_the_head_is_allowed(tmp_path, predicate):
    """
    Control for #12, items 2 and 3: only rule bodies are checked for malformed or
    unsupported built-ins. A rule head asserts triples, so it may use any predicate.

    predicate: the built-in predicate the rule head asserts.
    """
    r = run(tmp_path, f"{{ ?x ex:a ?a }} => {{ ?x {predicate} ?a }} .")
    assert r.returncode == 0, r.stderr[-300:]
    assert {ln.split()[0] for ln in r.stdout.splitlines() if ln} == {
        "<http://example.org/u>",
        "<http://example.org/v>",
    }


@pytest.mark.parametrize(
    "body, expected",
    [
        ("?x ex:a ?a . ?a math:notEqualTo 5", "uv"),
        ("?x ex:a ?a . ?a math:notGreaterThan 5", "u"),
        ('?x ex:t ?t . ?t string:startsWith "ab"', "u"),
        ('?x ex:t ?t . ?t string:endsWith "bc"', "u"),
        ('?x ex:t ?t . ?t string:contains "b"', "u"),
        ('?x ex:t ?t . ?t string:containsIgnoringCase "B"', "u"),
        ('?x ex:t ?t . ?t string:equalIgnoringCase "ABC"', "u"),
        ('?x ex:t ?t . ?t string:notEqualIgnoringCase "ABC"', "v"),
        ('?x ex:t ?t . ?t string:greaterThan "abc"', "v"),
        ('?x ex:t ?t . ?t string:lessThan "xyz"', "u"),
        ('?x ex:t ?t . ?t string:notGreaterThan "abc"', "u"),
        ('?x ex:t ?t . ?t string:notLessThan "xyz"', "v"),
        ('?x ex:t ?t . ?t string:matches "^a.c$"', "u"),
        ('?x ex:t ?t . ?t string:notMatches "^a.c$"', "v"),
    ],
)
def test_listed_filter_builtins_work(tmp_path, body, expected):
    """
    Regression test for #12, item 4: the `math:` and `string:` filter built-ins listed
    in `FILTERS` load and evaluate, instead of crashing because their entry is `None`, a
    stub, or calls a method `str` does not have.

    body: the rule body, which tests `ex:a` (`ex:u` 2, `ex:v` 9) or `ex:t` (`ex:u`
    "abc", `ex:v` "xyz").
    expected: the local names of the subjects the rule must derive, and no others.
    """
    r = run(tmp_path, f"{{ {body} }} => {{ ?x a ex:Hit }} .")
    assert r.returncode == 0, r.stderr[-300:]
    assert set(subjects(r.stdout, TYPE, HIT)) == {
        f"<http://example.org/{name}>" for name in expected
    }


def test_bfp_answers_a_rule_with_a_functional_builtin(tmp_path):
    """
    Regression test for #12, item 5: `fuxi.proof` answers a query over a rule whose body
    has a functional math built-in (`(?a 5) math:sum ?l . ?l math:lessThan 10`), instead
    of crashing with `StopIteration` in `build_natural_sip`.
    """
    r = run(
        tmp_path,
        "{ ?x ex:a ?a ; ex:s ?s . (?a 5) math:sum ?l . ?l math:lessThan 10 } => "
        "{ ?x a ex:Hit } .",
        runner=PROOF,
        extra=(
            "--ns",
            "ex=http://example.org/",
            "--why",
            "SELECT ?x WHERE { ?x a ex:Hit }",
        ),
    )
    assert "StopIteration" not in r.stderr, r.stderr[-200:]
    assert "http://example.org/u" in r.stdout
