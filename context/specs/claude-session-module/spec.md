# One Claude session module for every session

Story: #176

Status: draft

## Spec

Today three parts of the backend start Claude, each with its own cost, error and retry rules. After this story every session and reader call follows the same rules, and a session fix lands in one place.

- Behaviour: a run works as before, with these differences.
  - A cost that Claude does not report shows as unknown, never as 0.
  - An analysis session that ends with an error result fails the run with that reason, and its cost is kept.
  - A session that ends without a result fails the run in both phases. The run no longer keeps the last reply of such an extraction session.
  - The progress text of an analysis tool call becomes a short description, as in the extraction. Today it is the raw input, cut at 300 characters.
  - A model proposal answer that is not a JSON object fails at once. Today it gets a second try.
- Behaviour that stays: reader calls are tried 3 times with 600 s per try; a rate limit waits 30 s, doubling to 480 s, without using up a try. A session is never tried again.
- Out of scope: the supervisor (#148); the layout of `analysis/events.jsonl` (#179); the read-only copy and changed-files check of a work folder (#157); the options of `.claude/skills/extract-game-components/extract.py`; the other moves of ADR 0011 (#182).

Success criteria:

- [ ] Every session and reader call in `backend/app/` starts through `app/claude.py`.
- [ ] No other module in `backend/app/` imports `query` or builds `ClaudeAgentOptions`.
- [ ] `analysis/` imports nothing from `extraction/`.
- [ ] Tests fake sessions at the module's seam, without monkeypatching `query`.
- [ ] `backend/tests/recorded/sessions/` has one recorded stream per kind.
- [ ] A test covers the retry and rate-limit rules of reader calls.
- [ ] An unknown cost is `None` in every result and `null` in the run's files.
- [ ] `ReaderError` is gone; the run code catches `SessionError`.

## Plan

Stack and architecture:

- `backend/app/claude.py` starts three kinds: extraction session, analysis session (new, resumed, repair round) and reader call. It owns each kind's tools, permission mode, guard, budget and environment, the message loop, the session events and the error rules.
- The module takes its message stream from an adapter: the SDK in production, a recorded or hand-built stream in tests.
- `backend/app/extraction/reader.py` moves to `backend/app/reader.py`. `Reader`, `ClaudeReader` and `RecordedReader` stay as the interface for reader calls. `guard.py` is already a shared module.
- Callers keep their system prompt text, folder setup and result checks: `extraction/skill.py`, `extraction/proposal.py`, `analysis/session.py`, `analysis/repair.py`. `analysis/session.py` keeps writing `analysis/events.jsonl` from the module's events.
- `isolated_options` and `SessionExtras` stay public: the parity test of `extract.py` uses them.

Constraints:

- A shared module imports only shared modules (ADR 0011).
- #176 does not wait for #182. `run/` does not exist yet, so `extraction/run_phases.py` catches `SessionError`.
- `CostRecord.cost_usd` is a `float`. A `null` in `work/proposal.json` makes the run's save fail, and after that no new run starts. The type changes together with the cost. This is a data format change that ADR 0015 does not name, so a person approves it.
- Nothing outside `backend/` reads `analysis_cost_usd`; its change to `float | None` is decided in ADR 0015.
- Overlapping open PRs: #204 (`skill.py`, `run_phases.py`, `guard.py`, `analysis/__main__.py`), #201 (`skill.py`, `__main__.py`, `runs.py`), #208 (`run_phases.py`), #199 and #161 (tests). Build after they are merged, or rebase on each.

Decisions: [0015](../../decisions/0015-one-claude-session-module.md), [0011](../../decisions/0011-module-boundaries.md), [0012](../../decisions/0012-tests-use-recorded-llm-responses.md) (0015 replaces its `query` seam).

Open questions, to answer before `ready`:

1. `[nog invullen]` The cost over rounds. A resumed session reports its running total (#191). PR #208 therefore keeps the largest value (`max`), and an unknown round counts as 0. ADR 0015 assumes that rounds are added up. Options:
   - (a) ADR 0015 as written: `null` when one round is unknown.
   - (b) `null` when the last round is unknown. Proposal.
   - (c) As #208: keep the largest known total.
2. `[nog invullen]` The model. ADR 0015 lists what a caller gives, and the model is not in that list. Proposal: the caller gives it, as `Settings` has one model per kind.
3. `[nog invullen]` Does a reader try that timed out make the sum of the call unknown?
4. `[nog invullen]` Where `Answer` and `SessionError` live. ADR 0015 says `claude.py` uses `reader.py`, and `ClaudeReader` uses `claude.py`: that is an import cycle. Proposal: both live in `claude.py`, and `claude.py` does not import `reader.py`.
5. `[nog invullen]` The home of the allowed `extract.py` command, which `claude.py` and `skill.py` both need. Proposal: a constant in `claude.py`.
6. `[nog invullen]` The event kind of the module, as `claude.py` cannot import `run_models.EventKind`. Proposal: its own `tool_call` or `text` type.
7. `[nog invullen]` The recorded streams: the file format, the name of the setting in `settings.py`, what is cut before commit (size and game material), and whether the analysis stream includes a resume.
8. `[nog invullen]` Who records the streams, and with what budget. This costs money; one analysis session cost 13.98 USD in #191.

## Tasks

1. [ ] Task: move `reader.py` to the shared modules, with no change in behaviour.
   Check: `uv run pytest` passes; `grep -rn "extraction.reader\|from .reader" backend/app backend/tests` finds only the new place.
2. [ ] Task: add the stream adapter and the reader-call kind to `claude.py`; `ClaudeReader` uses it; `SessionError` replaces `ReaderError`.
   Check: new tests for 3 tries, the 600 s limit and the 429 waits, with a hand-built stream and without real waiting; a reader that raises `SessionError` gives a failed run whose `error` is the message, without a `SessionError:` prefix.
3. [ ] Task: make an unknown reader cost `None` in `Answer`, `RecordedReader`, the sum over tries, the sum in `proposal.py` and `CostRecord`.
   Check: an answer without a cost ends the run `done` with `reads_cost_usd: null`, and a second run starts.
4. [ ] Task: move the analysis session (new, resumed, repair round) to the module.
   Check: `uv run pytest tests/test_analysis_session.py tests/test_repair_rounds.py tests/test_checkpoints.py` without a `query` monkeypatch; the option tests still assert the same fields; a new test for an error result that keeps its reason and cost.
5. [ ] Task: move the extraction session to the module.
   Check: `uv run pytest tests/test_skill.py tests/test_claude.py` without a `query` monkeypatch; the option tests still assert the same fields.
6. [ ] Task: make an unknown analysis cost `None` in `AnalysisResult`, `RunStatus.analysis_cost_usd`, `_record_session` and the print in `analysis/__main__.py`. Update the tests of #208 to the answer of open question 1.
   Check: a stream without a cost gives `analysis_cost_usd: null` in `run.json`.
7. [ ] Task: add the recording setting, off by default.
   Check: a replay test per kind reads a hand-built file in the recorded format.
8. [ ] Task (a person): record one stream per kind on a small game.
   Check: the replay tests pass on `backend/tests/recorded/sessions/`.
9. [ ] Task: update `docs/architecture/c4.md`, `docs/backend/pipeline-flow.md` and ADR 0015 with its twin ("adds up the rounds").
   Check: `grep -rn "extraction/reader\|ReaderError\|adds up the rounds" docs context/decisions backend` finds only history.

## Done

- [ ] Every task and its check passes.
- [ ] Every success criterion in Spec is met.
- [ ] `grep -rnE "\bquery\(|import.*\bquery\b|ClaudeAgentOptions\(" backend/app` finds only `claude.py`.
- [ ] The full test suite passes.
- [ ] Every answer to an open question that differs from ADR 0015 is in `context/decisions/` and `docs/decisions/`.
- [ ] Status at the top is `done`.
