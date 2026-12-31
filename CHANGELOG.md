# Changelog

All notable changes to FuXi are documented in this file.

The format is based on [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Libraries can define their own built-ins without changing FuXi, including ones that compute a value: `horn_from_n3(source, additional_builtins={MY.plus: Function(plus, arity=2)})`, or `ADDITIONAL_FILTERS` in the module given with `--builtins`. The rules carry the definitions, so they are given once and work in forward and backward chaining. FuXi's own functions, including `date:addDays`, are defined in the same way. See "Defining Your Own Built-ins" in the user manual. Tests: `test/test_builtin_extensions.py`.
- `date:addDays` (`http://metacognition.info/ontologies/DateBuiltins#`), calendar arithmetic to the day in rule bodies: `(?day -5) date:addDays ?other`. The count is an integer and may be negative. Dates are read by their text, `YYYY-MM-DD`, so plain strings and `xsd:date` literals both work, and the `string:` comparisons (`?done string:notLessThan ?other`), which now accept a computed value, put them in calendar order. An argument that is not such a date derives nothing. Tests: `test/test_date_builtin.py`.
- Functional math built-ins in rule bodies, for forward and backward chaining: `math:sum`, `math:difference`, `math:product`, `math:quotient`, `math:integerQuotient`, `math:remainder`, written with a list subject, `(?a ?b) math:sum ?c`. The result may be compared (`?c math:lessThan 6`), tested for equality with a body variable or a constant, or nested in another function. A result used in the rule head, or never used, is refused with `FunctionalBuiltinError`. Decimal literals are accepted by the comparison built-ins. Tests: `test/test_functional_builtins.py`.
### Changed
### Deprecated
### Removed
### Fixed
- A custom comparison given only to `horn_from_n3` works. Forward chaining silently derived nothing, and backward chaining failed with `KeyError`, because each looked the built-in up in a table of its own.
- Backward chaining no longer fails with `TypeError` when a computed value is tested with a built-in that has a SPARQL equivalent, as in `(?v 1) math:sum ?s . ?s log:equalTo 5`.
- Rules that FuXi cannot evaluate are refused with a `FunctionalBuiltinError` that names the problem (#12, items 1 to 3): a computed value in the rule head (it was reported as "never compared"), a functional built-in without a list subject, such as `?n math:sum (?a 1)`, and a `math:`, `string:` or `log:` built-in that FuXi does not implement, such as `math:negation` or `log:includes` (both were silently ignored).
- `fuxi.proof` (backward chaining) answers rules whose bodies contain comparison or functional math built-ins, instead of failing with `StopIteration` in `build_natural_sip` or `KeyError` in `specialize_conjuncts` (#12, item 5).
- Backward chaining evaluates a built-in only after the patterns that bind its variables. A rule whose body has two groups of patterns linked only by built-ins, such as "the visit's day is inside the period", failed with "has an unbound variable". A rule with no safe order is refused with an `InvalidSIPException` that names the rule (#14).
- A join that feeds the right side of another join matches its results one at a time, instead of merging every match found so far. In backward chaining, an open goal such as `?v ex:counts ?p` returned every combination of its variables. In forward chaining, a rule could fire with one of its patterns unmatched, for example applying a transitivity rule to a property that is not transitive (#16).
- Forward chaining checks that a fact really matches a pattern before a rule uses it. A constant in a pattern matched any term with the same text, so `?x ex:age 1` accepted the string `"1"`, and a variable used twice in a pattern, such as `?x ex:likes ?x`, matched two different terms (#18).
- Forward chaining keeps facts that differ only in datatype or language, or in being an IRI rather than a string. Facts were compared by their text, so `ex:a ex:v "1"` and `ex:a ex:v 1` counted as one fact and an answer was lost. This also stops a false "does not look like a valid URI" warning (#20).
- Every `math:` and `string:` comparison and test listed in `FILTERS` now works. `math:notEqualTo`, `math:notGreaterThan` and eight `string:` built-ins were registered as `None` and made rule loading fail with `TypeError`; `string:contains` and `string:equalIgnoringCase` crashed when evaluated. `string:lessThan` now compares lexical forms, as `string:greaterThan` does. `log:includes` and `log:notIncludes`, which were never implemented, are no longer registered as filters (#12, item 4).
### Security

---

## [2.1.0] — 2026-10-01

> Minor release: SPARQL BGP interlocution with ASK support and conjunctive
> joins, predicate partitioning for EDB/IDB/hybrid management, and OWL API
> refinements. Tested against the RDFS/RDF SPARQL 1.1 entailment harness
> and the OWL 1/OWL 2 test suites.

### Added

- `sparql_interlocution_basic_graph_pattern(...)` helper in
  `fuxi.SPARQL.utilities` for SELECT/ASK basic graph patterns that join
  derived and base predicates over a `TopDownSPARQLEntailingStore` via
  conjunctive `batch_unify` (SIP join).
- ASK query support in SPARQL BGP interlocution, including proved ground
  ASK goals.
- Conjunctive BGP join evaluation with proof capture, covered by
  `test/test_sip_imdb.py` and the `test_batch_unify_*` suites.
- `PredicatePartitioner` hierarchy (`fuxi/predicates.py`) for
  EDB/IDB/hybrid predicate management, including
  `SPARQLPredicatePartitioner`.
- `TruthMaintenanceGraphSerializer` in `fuxi.SPARQL.utilities`.
- Regression test for the `batch_unify` `rdf:type` routing bug
  (`test_batch_unify_derived_predicate_routing.py`) and namespace binding
  propagation tests (`test_namespace_bindings.py`).

### Changed

- `declare_annotation_property(predicate=None)` refactor in
  `fuxi.Syntax.InfixOWL`: fully backward compatible, defaulting to
  `self.identifier` so the predicate argument is optional.
- Namespace bindings are now propagated into adorned programs and goal
  literals.
- `batch_unify` fixed for `SPARQLServiceGraph` dict-based results.
- Removed the redundant `add_non_dhl_owl_rules` parameter.
- Stopped tracking the embedded `semantic-web-reasoner-skill` repo
  checkout (PR #8).
- Import blocks sorted per ruff isort (`I001`) across `lib/fuxi/` and
  `test/`; CI ruff checks synced with the local `AGENTS.md` commands.

### Fixed

- `batch_unify` routing of `rdf:type` patterns to derived predicates.
- Restored SIP arc construction in `build_natural_sip`.
- `test_sameAs.py` expectations updated for current `owl:sameAs`
  behavior (known transitivity gap still tracked).

---

## [2.0.1] — 2026-05-17

> Hotfix release addressing bugs and gaps discovered in the 2.0.0 initial
> release.

### Added

- `to_pml()` method on `TopDownSPARQLEntailingStore` for PML proof
  serialization using `NodeSet`/`InferenceStep` serialize paths.
- `OutputFormat.ADORNMENT` (`--output=adornment`) to print the adorned
  rule program from `goal_rule_sip_info`.
- SIP collection SVG fallback when `build_natural_sip` produces no triples
  (single-body rules) — renders chained SIP arcs, variable binding labels,
  and skolem-shortened identifiers.

### Changed

- `_render_rif()` now emits adorned rules alongside RIF output when
  `--why --method=bfp` is active.
- `_render_rdf()` now includes rules in N3 output.
- SIP collection rendering: removed "No SIP arcs" legend, chained
  `head → body[0] → body[1] → ...` order, deduplicated edges, shortened
  skolem labels, joined adornment strings (`^bf` not `^['b', 'f']`).

### Fixed

- `sparql_interlocution` `TypeError` when `batch_unify` yields `True` for
  proved ground ASK goals (`isinstance(answer, bool)` guard).
- Missing `Tuple`/`Identifier` imports in `Rete.Util`.
- Circular `ImportError` from module-level `TopDownSPARQLEntailingStore`
  import in `Rete.Util` (moved to lazy import).
- `KeyError` in `_add_rete_node` at `node.network.instantiations[node]`
  (`.get(node, 0)` across three sites).
- Graphviz DOT syntax error from angle-bracketed URIs (`_rete_label()`
  strips `<>` for unresolvable namespaces).
- Empty `sip-collection-svg` output for single-body rules (fallback via
  `adorned_program` parameter).
- `assert idx < 2` crash on conjunctive SPARQL queries (replaced with
  `logging.warning()`).
- Dead-code `store` parameter in `render_network()` (removed).

---

## [2.0.0] — 2026-05-15

> First tagged release of the modernized **FuXi-reincarnate** fork.
> Major rewrite: Python 3.13+, `snake_case` public API, split CLI,
> pytest, ruff, uv. See the [Migration from 1.4](#migration-from-14)
> section below.

### Added

- New `fuxi.types` module exposing `Triple`, `RDFTerm`, `Bindings`,
  `GraphLike` for downstream typing.
- `fuxi.SPARQL.utilities.owl_entailment_regime_graph(...)` for mediated
  entailment regime graph construction.
- `fuxi.SPARQL.service.SPARQLServiceGraph` — SPARQL service-graph
  wrapper for federated queries against a top-down entailment store.
- `fuxi.SPARQL.utilities.sparql_interlocution(...)` convenience helper.
- `Uniterm.unify_with(...)` method for variable-to-term binding
  extraction.
- SPARQL 1.1 entailment test harness covering RDFS and RDF regimes.
- Three focused CLI subcommands: `fuxi.core`, `fuxi.proof`, `fuxi.owl`.
- GitHub Actions CI and tag-based PyPI publishing workflow.
- `AGENTS.md` and `ARCHITECTURE.md` developer documentation.

### Changed

- **Python**: minimum supported version is now **3.13**.
- **Build**: project now uses **uv** as canonical environment manager
  and **ruff** as the single linter/formatter (replaces flake8, isort,
  black, pyupgrade).
- **Public API**: pervasive `CamelCase → snake_case` rename across
  `fuxi.Horn`, `fuxi.Rete`, `fuxi.SPARQL`, `fuxi.Syntax.InfixOWL`.
  See the [Migration from 1.4](#migration-from-14) for the full table.
- **CLI**: the legacy `fuxi` command remains as a compatibility router
  that delegates to `fuxi.core` / `fuxi.proof` / `fuxi.owl` based on
  flags.
- `TopDownSPARQLEntailingStore` constructor kwargs renamed:
  `DEBUG → debug`, `nsBindings → ns_bindings`,
  `identifyHybridPredicates → identify_hybrid_predicates`;
  `decisionProcedure` removed.
- `sparql_interlocution` moved from `fuxi.SPARQL.service` to
  `fuxi.SPARQL.utilities`.
- `_extract_goals` moved from `fuxi.Rete.CommandLine` to
  `fuxi.cli.shared`.
- Internal immutable mappings: `ImmutableDict → frozendict` for true
  immutability semantics.
- Proof and SIP rendering: `pydot → graphviz`.
- Test suite migrated from unittest/nose to **pytest** with fixtures.
- Bare `except:` blocks replaced with typed exception handling.
- String formatting upgraded to f-strings throughout.

### Deprecated

- The legacy `fuxi` console-script entry point. It may be removed in a
  future major release. New code should invoke `fuxi.core`,
  `fuxi.proof`, or `fuxi.owl` directly.

### Removed

- Python 2 / Python ≤3.12 support.
- `pydot` dependency (replaced by `graphviz`).
- `ImmutableDict` internal type (replaced by `frozendict`).
- `TopDownSPARQLEntailingStore` `decisionProcedure` kwarg.
- `RDFTuplesToSPARQL` (use `EDBQuery.as_sparql`).
- Legacy example scripts using deprecated APIs: `example1.py`,
  `example3.py`, `example4.py`, `example6.py`, `example7.py`.
- Legacy unittest runners: `test/suite.py`, `test/OWLsuite.py`,
  `test/SPARQL/test.py`.

### Fixed

- RDFS/ASK inference gaps in SPARQL 1.1 entailment harness.
- Two proof-capture regressions in OWL `differentFrom` test.
- OpenQuery proof regression.
- Inferred token handling: `addWME` invocation re-ordered after
  instantiation count update.
- Backward-chaining action propagation tracking and grounded query
  handling.
- Stale `_extract_goals` import path in `test/test_cli_sparql_parse.py`.
- `TopDownSPARQLEntailingStore` forward-reference hoisted into
  `TYPE_CHECKING` in `fuxi.SPARQL.utilities`.

### Known issues

- SPARQL 1.1 `bind01`–`bind08` BIND-heavy entailment tests fail
  pending richer algebra support in top-down query extraction
  (documented in `AGENTS.md`).
- `owl:sameAs` transitivity has a known correctness gap
  (`test/test_sameAs.py:46`).
- BFP variable leakage tracked in issue #8.

---

## Migration from 1.4

### CLI mapping

| Legacy invocation              | New invocation                    | Notes                                      |
|-------------------------------|-----------------------------------|--------------------------------------------|
| `fuxi facts.n3`               | `fuxi.core facts.n3`              | Forward chaining + RETE diagnostics        |
| `fuxi --why='Q' facts.n3`     | `fuxi.proof --why='Q' facts.n3`   | BFP query answering; `--why` required      |
| `fuxi --why='Q' --output=proof-graph facts.n3` | `fuxi.proof --why='Q' --output=proof-graph facts.n3` | Proof graph rendering via graphviz |
| `fuxi --why='Q' --output=sip-collection facts.n3` | `fuxi.proof --why='Q' --output=sip-collection facts.n3` | SIP graph rendering |
| `fuxi --dlp --output=man-owl onto.ttl` | `fuxi.owl --dlp --output=man-owl onto.ttl` | Manchester OWL rendering |
| `fuxi --class=C --property=P onto.ttl` | `fuxi.owl --class=C --property=P onto.ttl` | OWL inspection / DLP extraction |

The legacy `fuxi` entry point still works as a thin router in
`fuxi.Rete.CommandLine`. It is provided for backward compatibility and
may be removed in a future major release.

### Key CamelCase → snake_case renames

| Old name                  | New name                     |
|---------------------------|------------------------------|
| `SetupRuleStore`          | `setup_rule_store`           |
| `HornFromN3`              | `horn_from_n3`              |
| `MagicSetTransformation`  | `magic_set_transformation`   |
| `AdornLiteral`            | `adorn_literal`              |
| `BuildUnitermFromTuple`   | `build_uniterm_from_tuple`   |
| `generateTokenSet`        | `generate_token_set`        |
| `GenerateProof`           | `generate_proof`            |
| `PrettyPrintRule`         | `pretty_print_rule`         |
| `non_DHL_OWL_Semantics`   | `NON_DHL_OWL_SEMANTICS`     |
| `inferredFacts`           | `inferred_facts`            |
| `terminalNodes`           | `terminal_nodes`            |
| `queryNetworks`           | `query_networks`            |
| `edbQueries`              | `edb_queries`               |
| `feedFactsToAdd`          | `feed_facts_to_add`         |
| `buildNetworkFromClause`  | `build_network_from_clause` |
| `setupDescriptionLogicProgramming` | `setup_description_logic_programming` |
| `asSPARQL`                | `as_sparql`                 |
| `reportConflictSet`       | `report_conflict_set`       |
| `toRDFTuple`              | `to_rdf_tuple`              |
| `setOperator`             | `set_operator`              |
| `nsMap` (kwarg)           | `ns_map`                    |
| `RDFTuplesToSPARQL`       | `EDBQuery.as_sparql`        |

### Quick sed migration (review diffs before applying!)

```bash
find your_project -name '*.py' -type f -print0 | xargs -0 sed -i \
  -e 's/\bSetupRuleStore\b/setup_rule_store/g' \
  -e 's/\bHornFromN3\b/horn_from_n3/g' \
  -e 's/\bMagicSetTransformation\b/magic_set_transformation/g' \
  -e 's/\bAdornLiteral\b/adorn_literal/g' \
  -e 's/\bBuildUnitermFromTuple\b/build_uniterm_from_tuple/g' \
  -e 's/\bgenerateTokenSet\b/generate_token_set/g' \
  -e 's/\bGenerateProof\b/generate_proof/g' \
  -e 's/\bPrettyPrintRule\b/pretty_print_rule/g' \
  -e 's/\bnon_DHL_OWL_Semantics\b/NON_DHL_OWL_SEMANTICS/g' \
  -e 's/\binferredFacts\b/inferred_facts/g' \
  -e 's/\bterminalNodes\b/terminal_nodes/g' \
  -e 's/\bfeedFactsToAdd\b/feed_facts_to_add/g' \
  -e 's/\bbuildNetworkFromClause\b/build_network_from_clause/g' \
  -e 's/\basSPARQL\b/as_sparql/g' \
  -e 's/\bnsMap\b/ns_map/g' \
  -e 's/\bnsBindings\b/ns_bindings/g'
```

---

[Unreleased]: https://github.com/chimezie/FuXi-reincarnate/compare/v2.1.0...HEAD
[2.1.0]: https://github.com/chimezie/FuXi-reincarnate/releases/tag/v2.1.0
[2.0.1]: https://github.com/chimezie/FuXi-reincarnate/releases/tag/v2.0.1
[2.0.0]: https://github.com/chimezie/FuXi-reincarnate/releases/tag/v2.0.0
