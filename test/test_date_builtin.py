"""The functional built-in ``date:addDays``: calendar arithmetic, to the day.

In a rule body, ``(?day ?count) date:addDays ?other`` computes the ISO 8601 date
``?count`` days after ``?day``, or before it when the count is negative. Dates are read
by their text, so plain strings and ``xsd:date`` literals both work, and the ``string:``
comparisons put them in calendar order. Fixtures are synthetic.

Run: ``.venv/bin/python -m pytest test/test_date_builtin.py -q``
"""

from __future__ import annotations

from datetime import date

from hypothesis import given
from hypothesis import strategies as st
import pytest
from rdflib import XSD, Literal

from fuxi.Rete.BuiltinPredicates import DATE_NS, Expression

from .test_functional_builtins import derive, hits

PREFIXES = (
    f"@prefix date: <{DATE_NS}> .\n"
    "@prefix string: <http://www.w3.org/2000/10/swap/string#> .\n"
    "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n"
)


def add_days(day, count):
    return Expression(DATE_NS.addDays, [day, count]).evaluate({})


@pytest.mark.parametrize(
    "day, count, expected",
    [
        ("2024-02-27", 2, "2024-02-29"),  # leap day
        ("2026-01-05", -10, "2025-12-26"),  # back across a year end
        ("2026-03-01", -1, "2026-02-28"),
        ("2026-01-05", 0, "2026-01-05"),
    ],
)
def test_adds_and_subtracts_calendar_days(day, count, expected):
    assert add_days(Literal(day), Literal(count)) == Literal(expected)
    typed = add_days(Literal(day, datatype=XSD.date), Literal(count))
    assert typed == Literal(expected, datatype=XSD.date)


@pytest.mark.parametrize(
    "day, count",
    [
        ("2026-02-30", 1),  # no such day
        ("2026-01-05T09:00:00", 1),  # not to the day
        ("2026-01-05", 1.5),
        ("9999-12-31", 1),  # past the last date Python can represent
    ],
)
def test_an_unusable_argument_has_no_value(day, count):
    assert add_days(Literal(day), Literal(count)) is None


@given(st.dates(), st.integers(-4_000_000, 4_000_000))
def test_the_same_number_of_days_back_is_the_first_date(day, count):
    """True for every date and count, unless the first step leaves the calendar (years 1 to 9999)."""
    start = Literal(day.isoformat(), datatype=XSD.date)
    other = add_days(start, Literal(count))
    if other is None:
        assert (
            not date.min.toordinal() <= day.toordinal() + count <= date.max.toordinal()
        )
    else:
        assert add_days(other, Literal(-count)) == start


@pytest.mark.parametrize("datatype", ["", "^^xsd:date"])
def test_a_window_with_a_negative_and_a_positive_offset(tmp_path, datatype):
    """2 days before the anchor to 5 days after it; one anchor is not a date."""
    days = {
        "early": "2025-12-28",
        "first": "2025-12-29",
        "last": "2026-01-05",
        "late": "2026-01-06",
    }
    facts = f'ex:anchor ex:start "2025-12-31"{datatype} .\n' + "".join(
        f'ex:{name} ex:day "{day}"{datatype} ; ex:of ex:anchor .\n'
        for name, day in days.items()
    )
    facts += (
        'ex:bad ex:day "2026-01-02" ; ex:of ex:unknown .\n'
        'ex:unknown ex:start "unknown" .\n'
    )
    rule = (
        "{ ?x ex:day ?d ; ex:of ?a . ?a ex:start ?s . "
        "(?s -2) date:addDays ?first . ?d string:notLessThan ?first . "
        "(?s 5) date:addDays ?last . ?last string:notLessThan ?d } => { ?x a ex:Hit } ."
    )
    assert derive(tmp_path, PREFIXES + rule, PREFIXES + facts) == hits("first", "last")


def test_result_equal_to_a_body_variable(tmp_path):
    facts = (
        'ex:u ex:start "2026-01-29" ; ex:next "2026-03-30" .\n'
        'ex:v ex:start "2026-01-29" ; ex:next "2026-03-31" .\n'
    )
    rule = (
        "{ ?x ex:start ?s ; ex:next ?n . (?s 60) date:addDays ?n } => { ?x a ex:Hit } ."
    )
    assert derive(tmp_path, PREFIXES + rule, facts) == hits("u")
