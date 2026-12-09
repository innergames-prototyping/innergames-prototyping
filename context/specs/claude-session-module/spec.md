# One Claude session module for every session

Story: #176

Status: draft

## Spec

Today three parts of the backend start Claude, each with its own cost, error and retry rules. After this story every session and reader call follows the same rules, and a session fix lands in one place.

- Behaviour: a run works as before, with these differences.
  - A cost that Claude does not report shows as unknown, never as 0.
  - An analysis session that ends with an error result fails the run with that reason, and its cost is kept.
- Behaviour that stays: reader calls are tried 3 times with 600 s per try; a rate limit waits 30 s, doubling to 480 s, without using up a try. A session is never tried again.
- Out of scope: the supervisor (#148); `analysis/events.jsonl` (#179); the read-only copy and changed-files check of a work folder (#157); the options of `.claude/skills/extract-game-components/extract.py`; the other moves of ADR 0011 (#182).

Success criteria:

- [ ] Every session and reader call in `backend/app/` starts through `app/claude.py`.
- [ ] No other module in `backend/app/` imports `query` or builds `ClaudeAgentOptions`.
- [ ] `analysis/` imports nothing from `extraction/`.
- [ ] Tests fake sessions at the module's seam, without monkeypatching `query`.
- [ ] `backend/tests/recorded/sessions/` has one recorded stream per kind.
- [ ] A test covers the retry and rate-limit rules of reader calls.
- [ ] An unknown cost is `None` in every result and `null` in `run.json`.
- [ ] `ReaderError` is gone; the run code catches `SessionError`.

## Plan

Stack and architecture:

- `backend/app/claude.py` starts three kinds: extraction session, analysis session (new, resumed, repair round) and reader call. It owns each kind's tools, permission mode, guard, budget and environment, the message loop, the session events and the error rules.
- The module takes its message stream from an adapter: the SDK in production, a recorded or hand-built stream in tests.
- `backend/app/extraction/reader.py` moves to `backend/app/reader.py`. `Reader`, `ClaudeReader` and `RecordedReader` stay as the interface for reader calls. `guard.py` is already a shared module.
- Callers keep their system prompt text, folder setup and result checks: `extraction/skill.py`, `extraction/proposal.py`, `analysis/session.py`, `analysis/repair.py`.

Constraints:

- A shared module imports only shared modules (ADR 0011). `claude.py` cannot import `extraction/`, so the allowed `extract.py` command of the extraction session needs one home that both can use.
- No file in `frontend` or elsewhere outside `backend/` reads `analysis_cost_usd`; the change to `float | None` is decided in ADR 0015.
- Overlapping open PRs: #204 (`skill.py`, `run_phases.py`, `guard.py`, `analysis/__main__.py`), #201 (`skill.py`, `__main__.py`, `runs.py`) and #208 (`run_phases.py`). Build after they are merged, or rebase on each.
- Recording the real streams costs money and needs a developer with a Claude login or `ANTHROPIC_API_KEY`. An agent does not do it unasked.

Decisions: [0015](../../decisions/0015-one-claude-session-module.md), [0011](../../decisions/0011-module-boundaries.md), [0012](../../decisions/0012-tests-use-recorded-llm-responses.md) (0015 replaces its `query` seam).

Open questions:

1. `[nog invullen]` The cost over rounds. ADR 0015 says the total is `null` as soon as one round's cost is unknown, and assumes that rounds are added up. A resumed session reports its running total (#191), so PR #208 keeps the latest value instead. Proposal: the total is `null` only when the last round does not report a cost. This changes ADR 0015, so a person decides.
2. `[nog invullen]` The model. The 13 decisions of #176 list what a caller gives, and the model is not in that list. Proposal: the caller gives it, as `Settings` has one model per kind.
3. `[nog invullen]` The order with #182. `run/` does not exist yet. Proposal: build this first; `extraction/run_phases.py` catches `SessionError`.
4. `[nog invullen]` The file format of a recorded stream, and the name of the recording setting in `settings.py`.

## Tasks

1. [ ] Task: move `reader.py` to the shared modules, with no change in behaviour.
   Check: `uv run pytest` passes; `grep -rn "extraction.reader\|from .reader" backend/app backend/tests` finds only the new place.
2. [ ] Task: add the stream adapter and the reader-call kind to `claude.py`; `ClaudeReader` uses it; `SessionError` replaces `ReaderError`, also for an answer of the wrong type.
   Check: new tests for 3 tries, the 600 s limit and the 429 waits, with a hand-built stream and without real waiting.
3. [ ] Task: make an unknown cost `None` in `Answer`, `AnalysisResult`, the sum in `proposal.py`, `RunStatus.analysis_cost_usd`, the sum in `run_phases.py` and the print in `analysis/__main__.py`.
   Check: a test with a stream without a cost gives `null` in `run.json`. Needs open question 1.
4. [ ] Task: move the analysis session (new, resumed, repair round) to the module.
   Check: `uv run pytest tests/test_analysis_session.py tests/test_repair_rounds.py tests/test_checkpoints.py` without a `query` monkeypatch (5 today); a new test for an error result that keeps its reason and cost.
5. [ ] Task: move the extraction session to the module.
   Check: `uv run pytest tests/test_skill.py tests/test_claude.py` without a `query` monkeypatch (5 today).
6. [ ] Task: add the recording setting, off by default. A developer records one stream per kind on a small game.
   Check: one replay test per kind reads `backend/tests/recorded/sessions/`.
7. [ ] Task: update the docs that name the moved files.
   Check: `grep -rn "extraction/reader\|ReaderError" docs context backend` finds no stale text outside the ADRs.

## Done

- [ ] Every task and its check passes.
- [ ] Every success criterion in Spec is met.
- [ ] The full test suite passes.
- [ ] Open question 1 has an ADR change in `context/decisions/` and `docs/decisions/` if the answer differs from ADR 0015.
- [ ] Status at the top is `done`.
