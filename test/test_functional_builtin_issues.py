"""Replicating tests for FuXi issues involving functional builtins

The functional math built-ins (``(?a ?b) math:sum ?c`` and the others in ``FUNCTIONS``) are compiled at
parse time by ``RuleStore._compile_functional_builtins`` into ``Expression`` terms inside the comparison filters of the
rule body; ``BetaNode.propagate`` evaluates them from the current binding (``BuiltinPredicates.resolve``). Built-ins are
filters over bindings, never join nodes that bind a new variable.

Run: ``uv run --active python -m pytest test/test_functional_builtin_issues.py -q``
"""
from __future__ import annotations

import subprocess
import sys

import pytest

PREFIXES = (
    "@prefix ex: <http://example.org/> .\n"
    "@prefix math: <http://www.w3.org/2000/10/swap/math#> .\n"
    "@prefix string: <http://www.w3.org/2000/10/swap/string#> .\n"
)
CORE = "import sys; from fuxi.cli.core import main; main(sys.argv[1:])"
PROOF = "import sys; from fuxi.cli.proof import main; main(sys.argv[1:])"
HIT = "<http://example.org/Hit>"
FACTS = 'ex:u ex:a 2 ; ex:t "abc" ; ex:s 100 .\nex:v ex:a 9 ; ex:t "xyz" ; ex:s 100 .\n'


def run(tmp_path, rules: str, facts: str = FACTS, runner: str = CORE, extra: tuple = ()):
    """Run a FuXi command in a fresh interpreter so a crash cannot take the test process with it."""
    (tmp_path / "r.n3").write_text(PREFIXES + rules)
    (tmp_path / "f.n3").write_text(PREFIXES + facts)
    cmd = [sys.executable, "-c", runner, "--rules", str(tmp_path / "r.n3"), "--input-format", "n3", *extra]
    if runner == CORE:
        cmd += ["--output", "nt"]
    return subprocess.run([*cmd, str(tmp_path / "f.n3")], capture_output=True, text=True, timeout=60, check=False)


def subjects(stdout: str, predicate: str, obj: str) -> set[str]:
    return {ln.split()[0] for ln in stdout.splitlines() if ln.split()[1:3] == [predicate, obj]}


TYPE = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"


def test_control_list_subject_functional_builtin_in_forward_chaining(tmp_path):
    '''
The list-subject form for forward chaining: with `(?a 5) math:sum ?l . ?l math:lessThan 10`,
`ex:u` (`ex:a 2`) is derived and `ex:v` (`ex:a 9`) is not.
    '''
    r = run(tmp_path, "{ ?x ex:a ?a . (?a 5) math:sum ?l . ?l math:lessThan 10 } => { ?x a ex:Hit } .")
    assert r.returncode == 0 and subjects(r.stdout, TYPE, HIT) == {"<http://example.org/u>"}


@pytest.mark.xfail(strict=True, reason="a computed result in the head is refused")
def test_functional_builtin_result_in_the_head_is_derived(tmp_path):
    '''
See: https://github.com/chimezie/FuXi-reincarnate/issues/12
A functional math built-in's result cannot be used in a rule head (and the error names the wrong cause)
    '''
    r = run(tmp_path, "{ ?x ex:a ?a . (?a 1) math:sum ?n } => { ?x ex:next ?n } .")
    assert r.returncode == 0
    assert '<http://example.org/u> <http://example.org/next> "3"' in r.stdout


@pytest.mark.xfail(strict=True, reason="the reversed form derives nothing, silently")
def test_reversed_functional_builtin_form_answers_or_refuses(tmp_path):
    '''
See: https://github.com/chimezie/FuXi-reincarnate/issues/12
A functional built-in written with the list as object (`?n math:sum (?a 1)`) matches nothing, silently
    '''
    r = run(tmp_path, "{ ?x ex:a ?a . ?n math:sum (?a 1) . ?n math:equalTo 3 } => { ?x a ex:Hit } .")
    answered = subjects(r.stdout, TYPE, HIT) == {"<http://example.org/u>"}
    refused = r.returncode != 0 and "built-in" in r.stderr.lower()
    assert answered or refused


@pytest.mark.xfail(strict=True, reason="an unimplemented built-in is silently ignored")
def test_unimplemented_builtin_is_reported(tmp_path):
    '''
See: https://github.com/chimezie/FuXi-reincarnate/issues/12
A built-in FuXi does not implement (`math:negation`) is silently treated as an ordinary pattern
    '''
    r = run(tmp_path, "{ ?x ex:a ?a . (?a 1) math:negation ?n . ?n math:lessThan 0 } => { ?x a ex:Hit } .")
    assert "built-in" in (r.stderr + r.stdout).lower() or r.returncode != 0


@pytest.mark.xfail(strict=True, reason="FILTERS entries that are None crash at parse time")
@pytest.mark.parametrize(
    "body",
    [
        "?x ex:a ?a . ?a math:notEqualTo 5",
        "?x ex:a ?a . ?a math:notGreaterThan 5",
        '?x ex:t ?t . ?t string:startsWith "ab"',
        '?x ex:t ?t . ?t string:contains "b"',
    ],
)
def test_listed_filter_builtins_work(tmp_path, body):
    '''
See: https://github.com/chimezie/FuXi-reincarnate/issues/12
Comparison and string built-ins listed in `FILTERS` as `None` crash at parse time; `string:contains` crashes when evaluated
    '''
    r = run(tmp_path, f"{{ {body} }} => {{ ?x a ex:Hit }} .")
    assert r.returncode == 0, r.stderr[-300:]
    assert "<http://example.org/u>" in subjects(r.stdout, TYPE, HIT)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="StopIteration in build_natural_sip")
def test_bfp_answers_a_rule_with_a_functional_builtin(tmp_path):
    '''
See: https://github.com/chimezie/FuXi-reincarnate/issues/12
`fuxi.proof` crashes with `StopIteration` in `build_natural_sip` on a rule body with a functional math built-in
    '''
    r = run(
        tmp_path,
        "{ ?x ex:a ?a ; ex:s ?s . (?a 5) math:sum ?l . ?l math:lessThan 10 } => { ?x a ex:Hit } .",
        runner=PROOF,
        extra=("--ns", "ex=http://example.org/", "--why", "SELECT ?x WHERE { ?x a ex:Hit }"),
    )
    assert "StopIteration" not in r.stderr, r.stderr[-200:]
    assert "http://example.org/u" in r.stdout
