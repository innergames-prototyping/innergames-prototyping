# Testing strategy

Story: #113

Status: done

## Spec

Every team member knows which tests a task needs and how to write them.

- The kinds of test (unit, schema, API and pipeline, end to end) and what each covers.
- How LLM calls are tested without tokens.
- How the simulation is checked for the same result on the same seed.
- The rule for when a task needs a test.
- Out of scope: new test tools, CI (#112), a network block or a recording tool.

Success criteria:

- [x] `docs/project/TestingStrategy.md` answers the four points of #113.
- [x] ADR 0012 has its details in `context/decisions/` and `docs/decisions/`.
- [x] The test suite commands on the page run as written, and the same-seed check works on a real run.

## Tasks

1. [x] Write `docs/project/TestingStrategy.md` and list it in `meta.json` and `docs/index.md`.
   Check: the page is in the docs site build.
2. [x] Fill in ADR 0012 in both folders and point the Code Guidelines to the page.
   Check: `diff <(ls context/decisions) <(ls docs/decisions | grep -v meta.json)` prints nothing.
3. [x] Run the test suite commands on the page, and the same-seed check on a real run.
   Check: `uv run pytest` passes; `mutation_tests.py` prints `58 breakages. ALL CAUGHT`; the rerun records equal the stored ones.

## Done

- [x] Every task and its check passes.
- [x] Every success criterion is met.
