# Testing Strategy

Date: 7 Dec 2026

## Introduction

This page says which kinds of test the project has, what each one covers and when a task needs one. It describes the tests as they are on `staging` today, and marks what is still missing.

The rules for writing a test are in the [Code Guidelines](CodeGuidelines.md#tests). The checks before a merge are in the [Development Workflow](DevelopmentWorkflow.md#6-run-the-checks).

## Status

Proposed. The team has not agreed to it yet.

`./scripts/check.sh` runs the tests on your own machine. GitHub runs the same script only on the pull request into `main` and after each push to `staging` and `main`, so run `./scripts/check.sh` before you open or update a pull request into `staging`. When `docs/` or `docs-site/` changed, also run `npm run build` in `docs-site/` (after `npm ci`): `check.sh` does not build the docs site. Ruff and mypy check the Python code. `tsc`, ESLint and Prettier check the TypeScript code ([ADR 0016](../decisions/0016-frontend-tools.md)).

## Kinds of test

| Kind | What it covers | Where | In the test suite |
| --- | --- | --- | --- |
| Unit | One function or class, with its inputs in memory or in `tmp_path`. Example: `test_cost.py`, `test_replay.py`. | `backend/tests/` | yes |
| Schema and contract | A data format matches its definition. `test_components_file.py` checks that the Pydantic model is the one generated from the skill's `export.schema.json`. The analysis kit's output check (`analysis-pipeline/system/00i_check_outputs.py`) checks a run folder against the output contract. | `backend/tests/`, `analysis-pipeline/tests/` | backend: yes. Kit: run by hand |
| API and pipeline | The FastAPI app from upload to results, with a fake Claude: runs, events, checkpoints and the result endpoints. Example: `test_one_run.py`, `test_checkpoints.py`, `test_run_results.py`. | `backend/tests/` | yes |
| End to end | A real run on a real game, with real Claude calls. It costs a few dollars per run and takes a long time. | by hand, see below | no |

The frontend uses Vitest with Testing Library in jsdom. A test renders a screen with the real routes (`renderRoute` in `frontend/src/test/`) and a fake API (`mockApi`), and checks what a designer sees: text, roles, where a link goes. Hooks and pure functions (error words, formats, run steps) get unit tests. The tests run with `npm test` in `frontend/`, or with `scripts/check.sh frontend`.

The fixture runs in `backend/tests/fixture_runs/` are run folders the real backend serves: done, waiting at A, waiting at B, failed, cancelled, interrupted, and done on a reused reading. `test_fixture_runs.py` checks that each one loads through the API. Use them to look at a screen by hand (`npm run dev:fixtures` in `frontend/`).

### Unit, schema and API tests

Run them from `backend/`:

```
uv run pytest
```

The suite never calls a real model and takes less than a minute.

### The analysis kit's output check

`analysis-pipeline/tests/mutation_tests.py` breaks a correct synthetic run in many ways, one at a time, and checks that the output check catches each one. The check's code is `analysis-pipeline/system/00i_check_outputs.py`, an instruction file of the kit, so the analysis session runs the same check before it finishes. `tools/check_outputs.py` only forwards to it, so the commands below keep that path. Run the suite after every change to `00i_check_outputs.py`, to the output contract or to the headline template (`00e_template_headline.json`), which the check's H0 compares `headline.json` with. From `backend/`, so that numpy is there:

```
uv run python ../analysis-pipeline/tests/make_fake_run.py /tmp/kit/competitive raw competitive
uv run python ../analysis-pipeline/tests/make_fake_run.py /tmp/kit/cooperative raw cooperative
uv run python ../analysis-pipeline/tests/make_fake_run.py /tmp/kit/no_tolerance raw competitive no_tolerance
uv run python ../analysis-pipeline/tests/make_fake_run.py /tmp/kit/no_target raw competitive no_target
uv run python ../analysis-pipeline/tests/mutation_tests.py /tmp/kit/competitive ../analysis-pipeline/tools/check_outputs.py /tmp/kit/cooperative /tmp/kit/no_tolerance /tmp/kit/no_target
```

It ends with `ALL CAUGHT`, and exits 1 when a breakage is missed. A change that adds a check to the validator also adds a breakage to `mutation_tests.py`.

### End to end

An end-to-end run is the only test of what Claude really answers. Do it by hand, on a small game first. From `backend/`:

- extraction only: `uv run python -m app.extraction run rules.pdf cards.pdf` (see the [backend README](https://github.com/innergames-prototyping/innergames-prototyping/blob/staging/backend/README.md#test-it));
- analysis only, on the results of an extraction: `uv run python -m app.analysis <folder> --rules rules.md --components components.json`;
- a whole run, extraction and analysis: the API, with the server running (see [Pipeline Flow](../backend/pipeline-flow.md)).

Write in the pull request which run you did, on which game, and what came out.

## LLM calls in tests

Tests never call a real model or the network ([ADR 0012](../decisions/0012-tests-use-recorded-llm-responses.md)). A test run costs no tokens and gives the same result each time.

The suite replaces Claude in four ways. Use the one that matches the code under test.

| Code under test | How the test replaces Claude | Example |
| --- | --- | --- |
| A Claude Agent SDK session or reader call (extraction skill, analysis, `ClaudeReader`) | Give the seam of `claude.py` a recorded or hand-built message stream (the `stream` argument); do not monkeypatch `query` ([ADR 0015](../decisions/0015-one-claude-session-module.md)). `replay_stream` reads a stream file. | `fake_session` in `test_skill.py`, `test_reader_call.py`, `test_recorded_streams.py` |
| The run manager and the API | Give `RunManager` a fake skill and analysis function, and a `RecordedReader` for the game model proposal. | `test_one_run.py`, `test_checkpoints.py` |
| Code that starts the `claude` CLI as a process (`extract.py`, `skill_run.sh`) | Put a fake `claude` script first on the `PATH`. It records its arguments and returns a planned answer. | `FakeClaude` in `test_extract_ask.py` |
| Code that reads a finished run | Point it at a recorded run folder in `backend/tests/recorded/<game>/`. | `test_run_results.py` |

Shared fake results and answers are in `backend/tests/fake_results.py`. `backend/tests/recorded/README.md` says where each recorded file comes from.

### Hand-written and recorded answers

Most fake answers are written by hand. That is enough for a test of the control flow: a session that fails, stops at the usage limit, ends without a result or writes no files.

A test that depends on the content of a real answer uses a recorded answer: the output of a real run, stored next to the test. Today only `recorded/lethal-dungeon/results/components.json` comes from a real game. The numbers in `recorded/lethal-dungeon/analysis/out/` are placeholders from the kit's synthetic run.

A message stream of a real session is recorded with `INNERGAMES_RECORD_SESSIONS_DIR` set to a folder: `claude.py` writes one `<kind>-<time>.jsonl` per session or reader call there, and `replay_stream` reads it back. The setting is off by default. A recording holds only what `claude.py` reads: the text and tool calls of the assistant messages, with each text in a tool input cut at 500 characters (a field that the short description of the tool call reads, `description`, `command` or `file_path`, stays whole when its cut would change that description), and the result with the reader answer whole. A real stream goes in `backend/tests/recorded/sessions/` (ADR 0015); none is there yet. `backend/tests/streams/` has a hand-built file per kind in the same format.

When a prompt or a skill changes, a recorded answer can become out of date. Record a new one in the same pull request, and say in `backend/tests/recorded/README.md` which run it came from.

## Same seed, same result

The simulation is not code in this repository. For each game, the analysis session writes a rules engine (`D02_engine_v<n>.py`) and a script that runs it (`D02_run.py`). The analysis kit asks for:

- a seeded random number generator in the engine (the brief, [`00a_START_HERE.md`](https://github.com/innergames-prototyping/innergames-prototyping/blob/staging/analysis-pipeline/system/00a_START_HERE.md), D2);
- `seed` and `game_id` in every per-game record (the output contract, `00b_output_contract.md` §4.3);
- a `D02_run.py` that runs any batch of the simulation ledger again, e.g. `python D02_run.py --engine v2 --purpose D5 --players 3 --seed-from 500001 --seed-to 501000` (the output contract, §1).

[ADR 0007](../decisions/0007-simulation-in-separate-process.md) (proposed) adds that the backend passes a seeded `random.Random` and runs generated code in a separate process with a time limit.

### What is checked today

The output check checks that each seed is inside its ledger batch (P3) and that D8 arms are paired with the baseline on the same seed (H7). It never runs code from a run, by design. The kit's brief does not ask the session to check "same seed, same result". So no check proves today that the same seed gives the same result.

### How to check it

Nothing automates this check yet. Do it by hand after a change to the analysis kit that touches the engine, `D02_run.py` or the ledger:

1. Copy the run's `analysis/out/` folder to a temporary folder. Do not change the run folder.
2. Pick a batch with `new_or_rerun: new` from `simulation_ledger` in `run_manifest.json`.
3. Run its first ten seeds again with the copied `D02_run.py`, in a separate process, with `--out-dir` in the temporary folder.
4. Compare each new per-game record with the stored record of the same `game_id`, in the per-game file the ledger names. Every field must be the same.

A difference means the engine uses randomness outside its seeded generator, or depends on the order of a set or dict.

This was tried on a real Uno run of 26 Nov 2026: ten seeds of the D4 batch and ten seeds of D5 gave records identical to the stored ones, every field.

### Simulation code in the repository

When simulation code is added to the repository, the rule in the [Code Guidelines](CodeGuidelines.md#tests) applies: a test sets a fixed seed and checks the exact result.

## When a task needs a test

A task needs a test in the suite when it:

- adds or changes behaviour in the backend;
- fixes a bug. The test fails without the fix;
- changes a data format. A schema test shows that the format and its definition match;
- adds a kind of Claude call, or changes how a session ends, fails or reports its cost. Use a fake from [LLM calls in tests](#llm-calls-in-tests);
- adds or changes a check in the kit's output check (`analysis-pipeline/system/00i_check_outputs.py`). Add a breakage to `mutation_tests.py`.

`playtime_recompute.py` has `tests/recompute_tests.py`, which runs it on the same synthetic runs. The other tools in `analysis-pipeline/tools/` have no tests yet. When you change one, run it on a synthetic run from `make_fake_run.py` and write the result in the pull request.

A task needs an end-to-end run by hand, and no new test in the suite, when it changes only prompt text: a `SKILL.md`, or a file in `analysis-pipeline/system/` other than `00i_check_outputs.py`. That file is code: a change to it needs the mutation suite above, and a breakage for each new check. Write the run in the pull request. A change to a file in `analysis-pipeline/system/` also updates its hash in `analysis-pipeline/tools/kit_hashes.json`, or `uv run pytest` fails.

A task needs no test when it changes only documentation or comments.

Name the test or the run in the Check of the task in the spec, and in the pull request where you say how you verified the change.

## Open questions

- Nothing blocks the network in the test suite. The review checks the rule in ADR 0012. A pytest plugin could enforce it, but that is a new dependency.
- There is no tool that records a real answer as a test file. Each recorded file is copied by hand.
- The output contract does not say where `D02_run.py` writes its records. The Uno run writes `<out-dir>/per_game.jsonl`. A fixed place is needed to automate the same-seed check as a step after the analysis, in a separate process.
- The tools in `analysis-pipeline/tools/` other than the output check and `playtime_recompute.py` have no tests.
