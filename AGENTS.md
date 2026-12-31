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
- **NEVER run a git or `gh` command that changes anything** (stage, commit, push, merge, rebase, tag, or create or edit an issue or PR), on any branch or worktree, even if a plan or skill says to. Instead, draft the text and hand over the commands for the developer to run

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

A fundamental principle testing should be the 80/20 Pareto principle: 20 percent of causes are often responsible for 80 percent of effects or outcomes.
Assume 20 percent of test conditions cover 80 percent of failures and defects.  As a result, **the selection of test conditions are
much more important than the volume of tests**.  5 core tests that cover the most critical parts of code is more useful than 100 that cover almost all of it.

- When issues are found, create tests that replicate the issue. Document those tests well enough to capture the context of the issue in markup that can be used directly to create a git issue, to understand what the failing test exercises (for unfixed issues), and to know how to address it.
- Keep the default run fast, cheap, and deterministic (unit tests only).
- Tests that hit unowned code or live services (DB, HTTP, browser) are integration tests:
    - Mark them `@pytest.mark.integration` and register the marker.
    - Exclude them by default via `addopts = '-m "not integration"'` in `pyproject.toml`.
- Don't mock third-party internals. Own the boundary and ship a real in-memory implementation alongside the production one.
- Let callers inject the `httpx.AsyncClient` so tests can use `MockTransport`.

### Using pytest with Hypothesis
As an alternative to creating an overabundance of test cases for maximal coverage, consider pairing the standard `pytest` unit tests with [`hypothesis`](https://hypothesis.readthedocs.io/en/latest/tutorial/introduction.html) property-based tests for core functionality: pure functions, parsers, state machines, and data transformations.

- Focus properties on invariants, round-trip consistency, idempotence, and oracle comparisons, never duplicating implementation logic inside test assertions
- Use broad `hypothesis.strategies` (including edge cases like empty inputs, Unicode, and negative numbers). Do not artificially restrict strategies or weaken tests to make them pass
- Keep default `max_examples` fast for local runs; configure heavier fuzzing via Hypothesis profiles in `conftest.py`.

## LLM Prompts

- Prompts sent to LLMs (Claude, OpenAI, OpenRouter, etc.) are content, not code.
- Keep them in [WordLoom](https://github.com/OoriData/WordLoom/) `.loom.toml` files under `prompts/`, loaded through a shared `prompts.py` module.
- Use WordLoom's [file inclusion](https://github.com/OoriData/WordLoom/blob/main/implementation.md#extension-file-inclusion) (`file:` / `glob:` / `dir:`) to compose prompts from external assets rather than pasting them into TOML.
- No inline `system = 'You are...'` strings in Python source.
- See the `python-prompting` skill for the full pattern.

## Debugging Failing Tests

When a failing test is to be fixed, the developer makes the fix (unless you are given explicit permission to do so and, in which case, this debugging section would not apply). 
The agent diagnoses the failure, then gives the developer, in its reply, everything needed to debug it: the run configuration, the rerun loop, the breakpoints with their conditions and current values, and cues to the solution (where to change, what to test for, what the test requires). The agent does not edit library code unless asked to, and it does not give finished code for the fix.

Every `xfail` replicating test carries a `## Debugging` section in its docstring, after `## How to fix` and before the
`Replicating test:` line. It lets a developer step through the failure in the PyDev debugger (PyCharm) and know when the
fix is complete. Write it as follows.
- **Write for a developer who has not read the code.** Before any breakpoint, explain in full sentences what a user sees,
  and provide sufficient background context needed to understand the line at fault. Define each library, class and term when it first appears. 
- **Say how the test reports the failure.** Name the exception or assertion that the developer will see, and where. If
  something catches the original error, say so, but the explanation of the exception should serve as further, informative context 
- **Explain every value.** For each expression at a breakpoint that is relevant to the underlying issue (or its resolution) provide its current value, what it should be after fix, and what it
  tells the developer about the defect.
- **Keep the defect and the fix apart.** Say whether a line of code causes the problem, shows it, or is where the fix belongs.
- **Describe the fix by its behaviour.** Say what it must achieve, where it belongs and why, without giving finished code.
- **How to run it.** Give the pytest node ID and say whether the failure happens in the test process or in a subprocess .
    - In-process: debug the pytest configuration for that node ID, with `--runxfail` under *Additional Arguments*, so
      that the strict `xfail` marker does not hide the real failure.
    - Subprocess: either enable *Attach to subprocess automatically while debugging* (Settings → Build, Execution,
      Deployment → Python Debugger), or give a *Module name* run configuration with the exact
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
  prints, not the values you expect. You can keep that check as a script in `test/debug_cues/` (one per issue), so the cues can be re-verified after the code moves.
- These scripts are local debugging aids: git **SHOULD** ignore the folder, so never commit them, and do not mention them in docstrings or issues.
- **Name the commit** that the line numbers and values were recorded on. Ensure code convention compliance before recording them. After each
  merge, rerun the cue scripts and correct the cues of the issues that are still open.
- **Verify the "after" values too.** Apply a trial fix in a scratch copy, never in the repository, and run every
  documented command there. A reproduction command must succeed once the defect is fixed; if it still fails, it has
  found another defect.
- **Warn about the tempting wrong fix.** If an obvious change passes the test but breaks something else, say so, and name
  the control test that guards against it.
- **Tests that capture the terminal** (for example, through Click's `CliRunner`) cannot be debugged with `pdb`. Say so,
  and have the cue script run the command directly.
- **Performance defects** that raise no error need no breakpoints. Give a measuring script that exits with 0 only when
  the defect is fixed.
- **Skipped is not passed.** If a test needs an optional dependency, say so in its docstring, and make sure that CI
  installs it. Read the number of skipped tests in the CI log, not only the result.
- **Before pushing a fix**, the developer runs `git show --stat HEAD` and confirms that it lists both the library file and the test file.
  The developer waits until `watch -n 20 gh pr checks` shows that every check has passed before merging.
- **When the test is fixed**, remove its xfail marker, delete its cue script, and reduce its docstring to the issue as it originally was: what was wrong, why, and what the test exercises. Leave out debugging, cues and the fix, which the commit covers. Correct any introduction that still says the test fails.
- **Explain the obvious alternative.** If an existing argument or helper looks sufficient, say why it is or is not.
- **Separate needed changes from optional ones**, and say what must be deleted.
- **Read the output, not only the test result**. Give the exact output to expect, and say when a test passes with a wrong one. Try variations of the input, such as another order, on the trial fix.

## Fixing Defects: From Issue to Merge

This is a cycle. Each pass takes the next open item of the master list, and ends on an updated `master`, from which the
branch for the item after it is created. The master list documents the items in a suggested order, informed by
interactions between defects and severity.

Rules for the agent, in every step:
- **The developer runs every command that changes git or GitHub.** The agent gives the exact commands, says what output
  to expect, and never offers to run them.
- **One item at a time, in one checkout.** No worktrees, and no commands for a later item before this one is merged.
- **Say which item and step this is** at the top of each hand-over, and stop there until the developer reports back.

Issues are drafted and filed once, before the first pass; steps 2 to 7 repeat for each item. An item that is not a defect,
such as tooling or a feature, has no issue: skip steps 1 and 3, and step 4 if the agent was asked to write the change.

1. **Issue.** The agent groups defects that share a cause, a trigger or a component into one issue, and gives independent
   ones their own. It drafts each issue from the docstrings of the replicating tests, checks that the reproductions
   work, and hands over the command that files it. The developer files the issue. The agent then adds the issue's number
   to the master list and every other reference to it.
2. **Branch.** The developer creates the item's branch from the updated `master` (`git switch -c fix/<topic>`, for
   example). One issue has one branch and one PR.
3. **Tests.** The developer commits the replicating tests, as strict `xfail`, as the first commit on the branch.
4. **Brief and fix.** The agent briefs the developer on the whole issue: the order of its defects, the cues for each (see
   "Debugging Failing Tests"), and the expected test totals. The developer implements the fix.
5. **Review and commit.** The agent reviews the fix, makes sure that any specifics about the debugging process and cues
   are removed (see above), and drafts the commit message. The developer commits.
6. **PR and merge.** The agent drafts the PR body, with `Fixes #<issue>`. The developer pushes the branch, opens the PR,
   waits for CI, merges, and deletes the branch, locally and on GitHub.
7. **Return to `master`.** The developer updates it: `git switch master && git pull --ff-only`. The agent then updates the
   master list, rechecks the cues that are still open, and hands over step 2 for the next item.
