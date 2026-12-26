"""
Tests for backward chaining (BFP) over a remote SPARQL endpoint, using a tiny in-process
endpoint and synthetic data.

1. Open goals (fixed in #16). With the rule
   ``Visit(v), partOf(v, p), Period(p) => counts(v, p)``, where v1 is part of p1 and v2
   of p2, the open query ``?v counts ?p`` must return those two pairs only, and not the
   cross product.
2. Built-ins in a rule body, used backward (fixed in #12 and #14). The sideways
   information passing (SIP) order must place a built-in after the patterns that bind
   its variables, even when only the built-in links two groups of patterns.

The controls beside them show that the endpoint, the rules and the queries are sound.
"""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer
from io import StringIO
import subprocess
import sys
import threading

import pytest
from rdflib import Graph, URIRef

requests = pytest.importorskip("requests")  # SPARQLServiceGraph posts with requests

from fuxi.Horn.HornRules import horn_from_n3  # noqa: E402
from fuxi.predicates import SPARQLPredicatePartitioner  # noqa: E402
from fuxi.SPARQL.service import SPARQLServiceGraph  # noqa: E402
from fuxi.SPARQL.utilities import sparql_interlocution_basic_graph_pattern  # noqa: E402

EX = "http://example.org/"
PREFIXES = (
    f"@prefix ex: <{EX}> .\n@prefix math: <http://www.w3.org/2000/10/swap/math#> .\n"
)
DATA = (
    PREFIXES
    + """
ex:v1 a ex:Visit ; ex:day 5  ; ex:partOf ex:p1 .
ex:v2 a ex:Visit ; ex:day 40 ; ex:partOf ex:p2 .
ex:p1 a ex:Period ; ex:start 1  ; ex:end 30 .
ex:p2 a ex:Period ; ex:start 31 ; ex:end 60 .
"""
)
JOIN_RULE = "{ ?v a ex:Visit ; ex:partOf ?p . ?p a ex:Period } => { ?v ex:counts ?p } ."
BUILTIN_RULE = (
    "{ ?v a ex:Visit ; ex:day ?d . ?p a ex:Period ; ex:start ?s ; ex:end ?e . "
    "?d math:notLessThan ?s . ?e math:notLessThan ?d } => { ?v ex:inWindow ?p } ."
)
LATE_RULE = (
    "{ ?v a ex:Visit ; ex:day ?d . ?p a ex:Period ; ex:end ?e . "
    "?d math:greaterThan ?e } => { ?v a ex:Late } ."
)
QUERY_HEAD = f"PREFIX ex: <{EX}> "
NS = {"ex": URIRef(EX)}


@pytest.fixture(scope="module")
def endpoint():
    """A SPARQL endpoint over DATA: POST a query, get SPARQL JSON results."""
    graph = Graph().parse(data=DATA, format="turtle")

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            query = self.rfile.read(int(self.headers["Content-Length"])).decode()
            body = graph.query(query).serialize(format="json")
            self.send_response(200)
            self.send_header("Content-Type", "application/sparql-results+json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):  # silence the request log
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def solutions(url: str, rule: str, query: str) -> set[tuple[str, ...]]:
    """
    Answer a query with a rule applied backward; return the local names of the bindings.

    url: the SPARQL endpoint that holds the facts.
    rule: the N3 rule, without its prefixes.
    query: the SELECT query, without its prefixes.
    """
    service = SPARQLServiceGraph(url)
    program = list(horn_from_n3(StringIO(PREFIXES + rule)))
    for clause in program:
        clause.ns_mapping.update(NS)
    tbox = Graph()
    for prefix, uri in NS.items():
        tbox.bind(prefix, uri)
    service.namespace_manager = tbox.namespace_manager
    partitioner = SPARQLPredicatePartitioner(
        service, rules=program, identify_hybrid_predicates=True, tbox_only_graph=tbox
    )
    store = partitioner.create_entailing_store(ns_map=NS).store
    result = sparql_interlocution_basic_graph_pattern(QUERY_HEAD + query, store)
    return {
        tuple(str(row[v]).rsplit("/", 1)[-1] for v in result.vars)
        for row in result.bindings
    }


# --- 1. open goals ---


def test_control_a_bound_goal_returns_only_its_own_row(endpoint):
    assert solutions(endpoint, JOIN_RULE, "SELECT ?p WHERE { ex:v1 ex:counts ?p }") == {
        ("p1",)
    }


def test_an_open_goal_returns_only_the_joined_pairs(endpoint):
    """
    Regression test for #16, example 1: an open goal does not mix its answers.

    The rows (v1, p1) and (v2, p2) used to be merged into one match, which then yielded
    every combination. ``test_beta_join.py`` covers the same defect in forward chaining.
    """
    assert solutions(endpoint, JOIN_RULE, "SELECT ?v ?p WHERE { ?v ex:counts ?p }") == {
        ("v1", "p1"),
        ("v2", "p2"),
    }


# --- 2. math built-ins in backward chaining ---


@pytest.fixture
def files(tmp_path):
    (tmp_path / "facts.n3").write_text(DATA)
    (tmp_path / "rule.n3").write_text(PREFIXES + BUILTIN_RULE)
    return tmp_path


def test_control_forward_chaining_handles_the_builtin_rule(files):
    done = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-m",
            "fuxi.cli.core",
            "--rules",
            str(files / "rule.n3"),
            "--input-format",
            "n3",
            "--output",
            "nt",
            str(files / "facts.n3"),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert f"<{EX}v1> <{EX}inWindow> <{EX}p1>" in done.stdout
    assert f"<{EX}v2> <{EX}inWindow> <{EX}p2>" in done.stdout
    assert f"<{EX}v1> <{EX}inWindow> <{EX}p2>" not in done.stdout


def test_a_builtin_rule_answers_a_bound_goal_backward(endpoint):
    """
    Regression test for #14: a built-in is evaluated after its variables are bound.

    Only the built-ins link the visit's patterns to the period's. The SIP order used to
    place ``math:notLessThan`` before the pattern that binds one of its variables.
    """
    assert solutions(
        endpoint, BUILTIN_RULE, "SELECT ?p WHERE { ex:v1 ex:inWindow ?p }"
    ) == {("p1",)}


def test_a_builtin_links_a_group_that_is_not_in_the_head_backward(endpoint):
    """
    Regression test for #14: the second group's variables are not in the rule head.

    No SIP order connects such a group without the built-in, so the patterns are matched
    in the order they are written, and the built-in filters the result.
    """
    assert solutions(endpoint, LATE_RULE, "SELECT ?v WHERE { ?v a ex:Late }") == {
        ("v2",)
    }


def test_the_proof_command_handles_the_builtin_rule(files):
    """Regression test for #14, through the ``fuxi.proof`` command."""
    done = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-m",
            "fuxi.cli.proof",
            "--rules",
            str(files / "rule.n3"),
            "--input-format",
            "n3",
            "--why",
            QUERY_HEAD + "SELECT ?p WHERE { ex:v1 ex:inWindow ?p }",
            "--output",
            "n3",
            str(files / "facts.n3"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert f"{EX}p1" in done.stdout
    assert f"{EX}p2" not in done.stdout
