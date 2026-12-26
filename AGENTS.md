# FuXi + RDFLib Agent Guide

FuXi (pronounced foo-shee) is a FuXi is a highly efficient, Python-based, bi-directional semantic web logical reasoning system. 
It works as a companion to RDFLib, a Python library for working with RDF.

It is being re-written for modern Python 3.9+ and changes are being made to the Fuxi-reincarnate-chimezie git repository.

The details of its original design are in ARCHITECTURE.md.

---

## Build, Lint, and Test Commands

### Modern Python (3.12+) Commands
```bash
# Install dependencies
uv pip install -e ".[dev]"

# Run all tests
uv run pytest test

# Run single test file
uv run pytest test/testOWL2.py

# Run specific test
uv run pytest test/testOWL.py --single-test OWL/TransitiveProperty/premises001 --ground-query

# Lint with ruff (replaces flake8, isort, black)
uv run ruff check lib/fuxi/ test/

# Format with ruff
uv run ruff format lib/fuxi/ test/

# Generate Sphinx docs
tox -e docs

# Coverage report (HTML in coverage/)
uv run pytest --cov=FuXi --cov-report=html
```

---

## Code Style Guidelines

### Ruff (Primary Linter & Formatter)

FuXi uses **ruff** as the single tool for linting and formatting. It replaces flake8, isort, black, and pyupgrade. Configuration is in `pyproject.toml` [tool.ruff] section.

```bash
# Lint
uv run ruff check lib/fuxi/ test/

# Auto-fix
uv run ruff check --fix lib/fuxi/ test/

# Format
uv run ruff format lib/fuxi/ test/

# Check formatting without changes
uv run ruff format --check lib/fuxi/ test/
```

**Enabled rules** (from pyproject.toml):
- `E`, `W`, `F`: Pyflakes (replaces flake8)
- `I`: isort (import sorting)
- `N`: Naming conventions
- `FA`: Future annotations
- `UP`: Pyupgrade

**Ignored rules**:
- `E501`: Line too long (handled by formatter)
- `E203`: Whitespace before ':'
- `E231`: Missing whitespace after ','

### General Python Conventions
- **Imports**: Organize as standard library → third-party → local imports. Use absolute imports. One import per line for multiple symbols from same module.
```python
import os
from typing import Any

import rdflib
from rdflib import Graph

from fuxi.local_module import something
```
- **Type hints**: Use `typing` module for public APIs and complex type flows. Prefer modern syntax: `dict[str, Any]` over `Dict[str, Any]`.
- **Naming conventions**:
  - Functions/variables: `snake_case` (e.g., `compute_score`, `user_id`)
  - Classes: `PascalCase` (e.g., `RDFGraph`, `LogicEngine`)
  - Constants: `UPPER_SNAKE_CASE` (e.g., `MAX_RETRIES`, `DEFAULT_NS`)
- **Error handling**: Raise specific exceptions (`ValueError`, `TypeError`). Never use bare `except:`. Provide meaningful error messages.
```python
if not isinstance(value, int):
    raise TypeError(f"Expected int, got {type(value).__name__}")
```
- **Logging**: Use `logging.getLogger(__name__)` for all logging. Avoid `print()` statements except in debug scripts.

---

## Testing Best Practices
Use pytest for all new tests.

### RDFLib pytest behavior
- Default flags: `--doctest-modules`, ignores paths: `admin/`, `devtools/`, `docs/`, `site/`
- Internet-dependent tests marked with `@pytest.mark.webtest`
- EARL reports written to `test_reports/*-HEAD.ttl` by default

### FuXi test organization
- Primary test directory: `FuXi-reincarnate-chimezie/test/`
- SPARQL-specific tests: `FuXi-reincarnate-chimezie/test/SPARQL/`
- OWL test suites: `test/testOWL.py` (OWL 1), `test/testOWL2.py` (OWL 2)
- SPARQL entailment harness: `test/SPARQL/test_sparql_entailment.py`
- SPARQL interlocution BGP API: `test/SPARQL/test_sparql_interlocution.py`

### Running FuXi Tests

See the [Testing section](../README.md#testing) in README.md for detailed examples.

```bash
# Run all tests
uv run pytest test

# Run OWL test suite with specific options
uv run pytest test/testOWL.py --single-test OWL/TransitiveProperty/premises001 --ground-query

# Run with debugging
uv run pytest test/testOWL.py --owl-debug --capture-proofs

# Run SPARQL entailment harness
uv run pytest test/SPARQL/test_sparql_entailment.py

# Run one SPARQL entailment case by manifest ID
uv run pytest test/SPARQL/test_sparql_entailment.py --single-test rdfs04
```

### SPARQL entailment harness architecture notes (agent-facing)

`test/SPARQL/test_sparql_entailment.py` is intentionally structured like the
OWL harnesses:

1. **Manifest collection** (`collect_sparql_entailment_test_cases`):
   - Parses the W3C entailment manifest
   - Filters to approved query-evaluation tests
   - Chooses supported regimes (`ent:RDFS`, `ent:RDF`)
   - Applies explicit `SKIP` reasons via pytest marks

2. **Entailment setup**:
   - Builds a fact graph from test data
   - Adds RDFS axiomatic triples for RDFS-regime runs
   - Extends the entailment rule program with regime-specific extra rules
     (`test/SPARQL/W3C/rdf-rdfs.n3` and RDF helper rules)
   - Constructs an entailing graph via
     `fuxi.SPARQL.utilities.owl_entailment_regime_graph`

3. **Query execution and comparison**:
   - Executes each manifest query against the entailing graph
   - Parses expected `.srx` result sets
   - ASK queries are strict boolean comparisons
   - SELECT-style result sets use subset comparison (expected bindings must be
     present; extra bindings are currently tolerated)

4. **Current boundaries**:
   - BIND-heavy tests (`bind01`-`bind08`) are known failures pending richer
     algebra support in top-down query extraction.
   - Some SPARQL-DL tests require OWL entailment strength beyond current
     RDFS/RDF harness mode and are explicitly skipped.

When editing this harness, prefer small, explicit transformations and keep the
collector, setup, and assertion paths separate (SRP) to reduce debugging
complexity.

---

## FuXi Domain Architecture (Quick Reference)

**Core philosophy**: Bi-directional reasoning (forward/bottom-up + backward/top-down) for Semantic Web data.

| Module | Purpose | Key Classes/Constants |
|--------|---------|----------------------|
| `fuxi.Horn` | Logic programming, RIF-BLD abstraction | Rule classes, safety constants |
| `fuxi.Rete` | RETE-UL network for forward chaining | ReteNetwork, Alpha/Beta nodes |
| `fuxi.DLP` | Description Logic Programs (OWL→rules) | DLProgram, translation utilities |
| `fuxi.LP` | Backwards Fixpoint Procedure (BFP) | Query answering engine |
| `fuxi.SPARQL` | Backward-chaining SPARQL store | Entailment registry |
| `fuxi.SPARQL.service` | SPARQL service graph wrapper | SPARQLServiceGraph, sparql_interlocution_basic_graph_pattern |

### Rule Safety Levels (`fuxi.Horn`)
```python
DATALOG_SAFETY_NONE   # No safety checks (fastest, unsafe rules allowed)
DATALOG_SAFETY_STRICT # Strict variable binding requirements
DATALOG_SAFETY_LOOSE  # Relaxed safety with warnings
```

---

## Practical Tips for Agents

1. **Before suggesting changes**: Always run `uv run ruff check lib/fuxi/ test/` and `uv run pytest <file>` to verify code quality.

2. **Use the right CLI command for examples/tests**:
   - `fuxi.core` for forward-chaining examples and RETE diagnostics
   - `fuxi.proof` for `--why` query solving and proof/SIP graph output
   - `fuxi.owl` for DLP/ontology and `--output=man-owl` workflows
   - `fuxi` remains a compatibility wrapper

3. **When working on FuXi**: Use pytest for all new tests. Legacy nose-based tests may have `@known_issue` markers in `setup.cfg`.

4. **Import ordering and formatting**: Use `uv run ruff check --fix lib/fuxi/ test/` to auto-fix imports and formatting issues.

5. **Type annotations**: Add types to new public APIs and complex internal functions. Legacy code may have minimal typing.

6. **Testing edge cases**: Review existing tests in `test/` for patterns before writing new ones.

7. **SPARQL queries in FuXi**: Use `sparql_interlocution_basic_graph_pattern` from `fuxi.SPARQL.utilities` for SELECT BGPs that join derived and base predicates over a `TopDownSPARQLEntailingStore`. It drives `batch_unify` (conjunctive SIP join) rather than `solve_triple_pattern`'s flat accumulation. Check `test/SPARQL/` for query test templates and expected result formats.

8. **Building documentation**: Run `tox -e docs` to build Sphinx documentation locally.

## General Principles

- **Script deterministic work.** Don't do reproducible, deterministic work in an ad hoc fashion; write a script for it. All deterministic tasks should be done by a deterministic system, i.e., a script (or a logic-based rule evaluation mechanism).
- **Third-party issues.** When issues in third-party tools are uncovered and the locations of their local git repositories are known:
    1. Create tests that replicate the issue.
    2. Document those tests well enough to capture the context of the issue in markup that can be used directly to create a git issue, to understand what the failing test exercises (for unfixed issues), and to know how to address it.

## Writing and Documentation Language

- For PR descriptions, code comments, commit messages, and requirement/planning documentation, always translate your internal AI language into simplified, readable, proper English. Your English output must pass an English professor's language test.
- When writing plans or requirement documentation, avoid the term "gates". Instead, use "decision tree" or "threshold" for the noun and verb senses.

## Python Language and Style

- Python 3.12+, unless otherwise specified.
- Use single outer quotes, including triple single quotes for docstrings (`'''`), unless existing docstrings use double quotes (`"""`).
- Try to stick to 120 characters per line.
- Be Pythonic. Avoid complex abstract class hierarchies for their own sake, though classes are fine in many usage patterns (dictionaries, dynamic dispatch, etc.).
- Don't use Pydantic; use dataclasses instead.
- Use type hints in moderation; don't litter the code with them.
    - No excess imports and symbols, e.g. use `type | None` rather than `Optional[type]`.
- Use iterator patterns as much as practical, along with functional programming approaches, including partials (currying) and decorators.

## Concurrency

- Use async (e.g. `asyncio`) wherever it makes sense.
- Avoid multithreading; multiprocessing is OK.
    - Multiprocessing for CPU-bound concurrency.
    - asyncio for I/O-bound, cooperative work, etc.

## Docstrings and Comments

- Document as many functions, classes, data structures, and modules that are not self-explanatory as possible.
    - The top of every module should have a docstring that tells a narrative of the module's purpose.
    - Methods and functions should document their arguments.
- Use a decent amount of comments: not *too* many, just enough that anybody familiar with the code can use them as a reference point. They are not meant to teach a newcomer every intricacy of the code, only to keep the savvy reader oriented.
- If it saves a line, put a comment after a line rather than above it, with the standard two spaces before the comment character, e.g. `CODE  # COMMENT`.
    - If that would break the 120-character guideline, put the comment above the line instead, as is standard convention.

## Packaging and Project Layout

- If there is a `pyproject.toml` in place, use it as the reference for coding conventions, builds, installs, etc.
- Basic packaging preferences, including when you have to supply your own `pyproject.toml`:
    - Prefer the hatchling build system over setuptools, poetry, etc. Avoid setuptools as much as possible. No `setup.py`.
    - Reusable Python modules are developed in the `src` folder and installed with e.g. `uv pip install .`, which includes proper mapping to the Python package namespace via `tool.hatch.build.sources`.
    - A CLI provided as part of a library should still be properly installed via `[project.scripts]` entry points, live in `src/cli/`, be installed via uv, and expose a `main()` function. Use `click` if complex options or command-line arguments are needed.

## Environment and Tooling (uv)

- Use uv, but pay attention to the following.
- **uv venv gotcha:** `uv run` uses the project's `.venv/` (auto-created), ignoring `$VIRTUAL_ENV`. `uv pip install` does the opposite: it follows `$VIRTUAL_ENV`, NOT the project `.venv/`. So `uv pip install .` run from inside an outer venv will *not* update what `uv run` sees. Either deactivate the outer venv before installing, or let `uv run` manage things.
- **`uv.lock` is not part of this dev loop:** `uv pip install` ignores `uv.lock` entirely, so nothing above ever consults a lock; a committed `uv.lock` is inert here, not a reproducibility guarantee. Only `uv sync` reads/writes it, and `uv sync` makes the target environment an *exact mirror* of the lock: it prunes anything not in that lockfile. That's actively wrong for a venv shared by more than one project (it strips out the other project's packages), and it tailors the environment to a single lockfile. We deliberately do **not** rely on `uv.lock` for reproducibility; prefer testing the actual built distribution via `uv pip install .`. If a specific repo genuinely needs locked, reproducible installs, adopt `uv sync` wholesale for that repo and give it its own dedicated (non-shared) venv.
- **Debugging package issues:** when modules aren't importing correctly after installation, check:
    - That you are in the correct virtualenv (you may have to ask the developer).
    - The package structure in site-packages (e.g. `ls -la /path/to/site-packages/package_name/`).

## Testing
- When issues are found, create tests that replicate the issue. Document those tests well enough to capture the context of the issue in markup that can be used directly to create a git issue, to understand what the failing test exercises (for unfixed issues), and to know how to address it.
- Keep the default run fast, cheap, and deterministic (unit tests only).
- Tests that hit unowned code or live services (DB, HTTP, browser) are integration tests:
    - Mark them `@pytest.mark.integration` and register the marker.
    - Exclude them by default via `addopts = '-m "not integration"'` in `pyproject.toml`.
- Don't mock third-party internals. Own the boundary and ship a real in-memory implementation alongside the production one.
- Let callers inject the `httpx.AsyncClient` so tests can use `MockTransport`.

## LLM Prompts

- Prompts sent to LLMs (Claude, OpenAI, OpenRouter, etc.) are content, not code.
- Keep them in [WordLoom](https://github.com/OoriData/WordLoom/) `.loom.toml` files under `prompts/`, loaded through a shared `prompts.py` module.
- Use WordLoom's [file inclusion](https://github.com/OoriData/WordLoom/blob/main/implementation.md#extension-file-inclusion) (`file:` / `glob:` / `dir:`) to compose prompts from external assets rather than pasting them into TOML.
- No inline `system = 'You are...'` strings in Python source.
- See the `python-prompting` skill for the full pattern.

## Debugging Failing Tests

When a failing test is to be fixed, the developer makes the fix (unless you are given explicit permission to do so and, in which case, this debugging section would not apply). The agent diagnoses the failure, then gives the developer, in its reply, everything needed to debug it: the run configuration, the rerun loop, the breakpoints with their conditions and current values, and cues to the solution (where to change, what to test for, what the test requires). The agent does not edit library code unless asked to, and it does not give finished code for the fix.

Every `xfail` replicating test carries a `## Debugging` section in its docstring, after `## How to fix` and before the
`Replicating test:` line. It lets a developer step through the failure in the PyDev debugger (PyCharm) and know when the
fix is complete. Write it as follows.

- **How to run it.** Give the pytest node ID and say whether the failure happens in the test process or in a subprocess
  (for example a `fuxi.cli.*` command run through `subprocess`).
    - In-process: debug the pytest configuration for that node ID, with `--runxfail` under *Additional Arguments*, so
      that the strict `xfail` marker does not hide the real failure.
    - Subprocess: either enable *Attach to subprocess automatically while debugging* (Settings → Build, Execution,
      Deployment → Python Debugger), or give a *Module name* run configuration (`fuxi.cli.proof`, …) with the exact
      parameters and the input files to create.
- **A rerun loop** that stops when the test passes:
  `until uv run pytest '<node id>' --runxfail -q --tb=short; do read -p 'Edit, then press Enter to rerun… '; done`
- **Breakpoints, in the order they are hit.** For each one, give:
    - The location: `path:line`, the function, and the code on that line. Line numbers move as code is edited, so the
      code text is what to search for. A breakpoint must sit on an executable line, never on a comment or a blank line.
    - A condition, when the line is hit more than once, so that the debugger stops only on the case that matters.
    - The expressions to evaluate (*Evaluate Expression*, Alt+F8, or *Watches*), with their values **now** and
      **after the fix**.
    - Whether the breakpoint should still fire after the fix. A breakpoint that no longer fires can be the sign of a
      correct fix (for example, a lazy generator that no longer needs to backtrack), so say so.
- **Layers.** When fixing one cause exposes the next, list the layers in order. For each, give the error it raises and
  the test that exposes it.
- **Verify the cues by script before writing them down.** Run the reproduction under `python -m pdb` in batch mode,
  with absolute paths in `b <path>:<line>, <condition>`, and print the documented expressions. Record the values it
  prints, not the values you expect. Keep that check as a script in `test/debug_cues/` (one per issue, for example
  `check_s3.py`), so the cues can be re-verified after the code moves.
- **When the test is fixed**, follow "Pushing Back Fixed Replicating Tests" below.

## Pushing Back Fixed Replicating Tests

Once a fix lands, the issue body in the test's docstring has served its purpose: the issue's history now belongs in
git, next to the change that resolved it. The developer makes the commits; the agent prepares the test and
documentation edits, drafts the commit messages and the PR body, and steps the developer through it.

- **The test.** Remove its `xfail` marker. For a parametrized test that is only partly fixed, move the marker onto the
  cases that still fail (`pytest.param(..., marks=pytest.mark.xfail(strict=True, reason=...))`). Do not loosen an
  assertion to make a test pass.
- **Its docstring.** Replace the issue body with a short regression note: the behaviour the test guards, and the issue
  (and item) it came from, for example `Regression test for #12, item 5: fuxi.proof answers a rule whose body has a
  functional built-in.` Delete `## Steps to reproduce`, `## Expected`, `## Actual`, `## Root cause`, `## How to fix` and
  `## Debugging`. A partly fixed test keeps an issue body that describes only the part still open.
- **Its debugging cues.** Delete the test's cues from its `test/debug_cues/` script, or delete the script when none
  remain. Run the scripts for the tests that are still open, and update any cue the fix moved.
- **Other tests the fix touches.** A test elsewhere whose `xfail` marker names the fixed cause (for example
  `raises=KeyError`) must be updated to its current failure, or the run fails. Run the whole suite, not just the file.
- **The fix commit carries the context the docstring loses.** To the best extent, when fixing issue items, hold the library
  change together with its test and edits, so there is a documented trail of how it was fixed and what files were involved.
- Its message has:
    - a subject in the imperative, naming the behaviour and the item: `Fix fuxi.proof for rules with a functional
      built-in (#12, item 5)`;
    - **Problem:** the symptom, from the old `## Summary` and `## Actual`;
    - **Cause:** the old `## Root cause`, corrected by what the debugging found. Each layer, if there were several;
    - **Fix:** what changed, file by file, and why;
    - **Tests:** the test node IDs that now pass, and the markers moved or removed;
    - `Refs #N` while other items of the issue are still open; `Fixes #N` only when the last one is fixed.
- **Separate commits** for work that is not a fix: a new feature the fixes build on (commit it first), conventions
  and documentation, and unrelated cleanups. Leave generated or local files, such as a `uv.lock` change, out unless
  they are intended.
- **The pull request.** Its body gives:
    - a summary;
    - the issue items it fixes, each with its commit;
    - the items and tests still open (the remaining `xfail` tests), so that reviewers know what is not covered;
    - how it was tested: the full-suite counts before and after;
    - anything a reviewer should look at closely.
  Leave the issue open while any item remains, and tick off the fixed items in it.
