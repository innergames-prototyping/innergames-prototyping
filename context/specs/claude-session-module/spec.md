# One Claude session module for every session

Story: #176

Status: ready

## Spec

Today three parts of the backend start Claude, each with its own cost, error and retry rules. After this story every session and reader call follows the same rules, and a session fix lands in one place.

- Behaviour: a run works as before, with these differences.
  - An analysis cost that Claude does not report shows as unknown, never as 0. The reader cost follows in a later PR (choice 3).
  - An analysis session that ends with an error result fails the run with that reason, and its cost is kept.
  - A session that ends without a result fails the run in both phases. The run no longer keeps the last reply of such an extraction session.
  - Analysis progress and `analysis/events.jsonl` use the same short tool call descriptions as extraction.
  - A model proposal answer that is not a JSON object fails at once. Today it gets a second try.
- Behaviour that stays: reader calls are tried 3 times with 600 s per try; a rate limit waits 30 s, doubling to 480 s, without using up a try. A session is never tried again.
- Out of scope: the supervisor (#148); the layout of `analysis/events.jsonl` (#179); the read-only copy and changed-files check of a work folder (#157); the options of `.claude/skills/extract-game-components/extract.py`; the other moves of ADR 0011 (#182).

Success criteria:

- [x] Every session and reader call in `backend/app/` starts through `app/claude.py`.
- [x] No other module in `backend/app/` imports `query` or builds `ClaudeAgentOptions`.
- [x] `analysis/` imports nothing from `extraction/`.
- [x] Tests fake sessions at the module's seam, without monkeypatching `query`.
- [ ] `backend/tests/recorded/sessions/` has one recorded stream per kind.
- [x] A test covers the retry and rate-limit rules of reader calls.
- [x] An unknown analysis cost is `None` in every result and `null` in `run.json` and the API. The reader cost follows in a later PR (choice 3).
- [x] `ReaderError` is gone; the run code catches `SessionError`.

## Plan

Stack and architecture:

- `backend/app/claude.py` starts three kinds: extraction session, analysis session (new, resumed, repair round) and reader call. It owns each kind's tools, permission mode, guard, budget and environment, the message loop, the session events and the error rules.
- The module takes its message stream from an adapter: the SDK in production, a recorded or hand-built stream in tests.
- `backend/app/extraction/reader.py` moves to `backend/app/reader.py`. `Reader`, `ClaudeReader` and `RecordedReader` stay as the interface for reader calls. `guard.py` is already a shared module.
- Callers keep their system prompt text, folder setup and result checks: `extraction/skill.py`, `extraction/proposal.py`, `analysis/session.py`, `analysis/repair.py`. `analysis/session.py` writes the module's events to `analysis/events.jsonl` and keeps staging's tool call wording and file layout.
- `isolated_options` and `SessionExtras` stay public: the parity test of `extract.py` uses them.

Constraints:

- A shared module imports only shared modules (ADR 0011).
- #176 does not wait for #182. `run/` does not exist yet, so `extraction/run_phases.py` catches `SessionError`.
- `CostRecord.cost_usd` is a `float`. A `null` in `work/proposal.json` makes the run's save fail, and after that no new run starts. The type changes together with the cost, in a later PR (choice 3).
- ADR 0015 makes `analysis_cost_usd` nullable. The frontend shows the known reading cost as a lower bound when the analysis cost is unknown.
- Overlapping open PRs: #201 (`skill.py`, `__main__.py`, `runs.py`), #199 and #161 (tests). Build after they are merged, or rebase on each.

Decisions: [0015](../../decisions/0015-one-claude-session-module.md), [0011](../../decisions/0011-module-boundaries.md), [0012](../../decisions/0012-tests-use-recorded-llm-responses.md) (0015 replaces its `query` seam).

Choices for this story (1, 2 and 4 change ADR 0015, which this branch updates):

1. Cost over rounds: a resumed session reports its running total (#191), so the analysis cost is the latest reported total. A round that reports less than an earlier round keeps the larger total, as #208 does with `max()`, also when a round in between reported no cost. It is `null` when the latest round reports no cost; a later round that reports a cost makes it known again.
2. Model: the caller gives it, as `Settings` has one model per kind.
3. Later, not in #176: a reader try without a result (timeout, crash) makes the cost of that call unknown, and `cost_usd` in `work/proposal.json` can be `null`. Until then the reader cost stays a `float` in `Answer` and `CostRecord`: a try without a result adds nothing, and a result without a cost counts as 0.
4. `Answer` and `SessionError` live in `claude.py`. `reader.py` imports them; `claude.py` does not import `reader.py`.
5. The allowed `extract.py` command is a constant in `claude.py`.
6. The module has its own `tool_call` or `text` event kind.
7. A recorded stream is a JSON Lines file, one message per line with its type, holding only what the module reads. Tool inputs are cut at 500 characters. Only a field that the short description of the tool call reads (`description`, `command`, `file_path`) stays whole, and only when its cut would change that description. The recording keeps each assistant message's `parent_tool_use_id` and the whole reader answer. The analysis recording has a new and a resumed session. The setting is `INNERGAMES_RECORD_SESSIONS_DIR`, off when unset. Real recorded streams go in `backend/tests/recorded/sessions/` (ADR 0015); hand-built streams in the same format stay in `backend/tests/streams/`.
8. youridegraef records the streams with `haiku` for every model setting, on a small game, for at most 5 USD.

## Tasks

1. [x] Task: move `reader.py` to the shared modules, with no change in behaviour.
   Check: `uv run pytest` passes; `grep -rn "extraction.reader\|from .reader" backend/app backend/tests` finds only the new place.
2. [x] Task: add the stream adapter and the reader-call kind to `claude.py`; `ClaudeReader` uses it; `SessionError` replaces `ReaderError`.
   Check: new tests for 3 tries, the 600 s limit and the 429 waits, with a hand-built stream and without real waiting; a reader that raises `SessionError` gives a failed run whose `error` is the message, without a `SessionError:` prefix.
3. [ ] Task (later PR, not in #176): make an unknown reader cost `None` in `Answer`, `RecordedReader`, the sum over tries, the sum in `proposal.py` and `CostRecord`.
   Check: an answer without a cost ends the run `done` with `reads_cost_usd: null`, and a second run starts; a call with one timed-out try has an unknown cost.
4. [x] Task: move the analysis session (new, resumed, repair round) to the module.
   Check: `uv run pytest tests/test_analysis_session.py tests/test_repair_rounds.py tests/test_checkpoints.py` without a `query` monkeypatch; the option tests still assert the same fields; a new test for an error result that keeps its reason and cost.
5. [x] Task: move the extraction session to the module.
   Check: `uv run pytest tests/test_skill.py tests/test_claude.py` without a `query` monkeypatch; the option tests still assert the same fields.
6. [x] Task: make an unknown analysis cost `None` in `AnalysisResult`, `RunStatus.analysis_cost_usd`, `_record_session` and the print in `analysis/__main__.py`. `_record_session` stores the latest reported total and keeps the larger one when a round reports less, as #208 does with `max()`.
   Check: a last round without a cost, or one that raises `SessionError`, gives `analysis_cost_usd: null` in `run.json`.
7. [x] Task: add the recording setting, off by default.
   Check: a replay test per kind reads a hand-built file in the recorded format in `backend/tests/streams/`; a test shows that a recording keeps only what the module reads and cuts tool inputs at 500 characters.
8. [ ] Task (youridegraef): record the streams of choice 8.
   Check: the replay tests pass on `backend/tests/recorded/sessions/`.
9. [x] Task: update `docs/architecture/c4.md`, `docs/backend/pipeline-flow.md` and the sentence about `main.py` in ADR 0011 and its twin.
   Check: `grep -rn "extraction[/.]reader\|ReaderError" docs context/decisions backend` finds only history.

## Done

- [ ] Every task and its check passes, except task 3 (later PR).
- [ ] Every success criterion in Spec is met.
- [x] `grep -rnE "\bquery\(|^\s+query,|import.*\bquery\b|ClaudeAgentOptions\(" backend/app` finds only `claude.py`.
- [x] The full test suite passes.
- [x] ADR 0015 and its twin match the built code.
- [ ] Status at the top is `done`.
