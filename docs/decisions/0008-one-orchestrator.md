# 0008. A Supervisor checks every step of a run

**Status:** accepted (2026-12-18)

## Context

A run is a fixed Python pipeline (`RunPhases`). It starts separate Claude Agent SDK sessions one after the other: the extraction session, the game model proposal and the analysis session. No session sees the whole run, so nothing notices when one step's output does not fit the next, and nothing decides what to do when a step fails. Today the only rule is fixed: a failed output check starts at most two repair rounds, and any error ends the run.

The team agreed to use Anthropic models only (ADR 0013).

The word "orchestrator" already names the Opus session that runs the extraction skill. To keep the two apart, the run-level session is the **Supervisor** (see `GLOSSARY.md`).

## Decision

The run code stays the state machine of a run: it owns the step order, the checkpoints, cancel, restart and the one-run slot. After each step it asks one Supervisor session per run whether to continue, retry or stop, and does what the Supervisor answers.

### Steps

A step is a part of a phase that ends in a result the Supervisor can check:

1. the extraction session;
2. the game model proposal;
3. each analysis round: the first, the one after checkpoint B, and each repair round;
4. the output check.

A checkpoint is not a step. Every run kind has a Supervisor: a full run, an analysis-only run and an extraction-only run. A run that reuses the extraction of a source run (ADR 0014) does not check the copied files again: the source run's Supervisor already did. Its first summary names the source run.

### What the Supervisor sees and does

- One session per run, resumed at each step boundary, so it sees the whole run. Its id is in `run.json`, so it survives a restart, as the analysis session does at checkpoint B.
- Python first checks what it can: the files exist, the JSON parses, the session result has no error. The Supervisor judges fit and quality, for example whether every component the rules name is in `components.json`.
- Each boundary gives it a short summary (step, outcome, cost, files written). It can read the run folder with `Read`, `Grep` and `Glob`, behind the guard. It cannot run commands or change files.
- Its brief is one system prompt with a short check list per step. It answers `decision` (`continue`, `retry` or `stop`), `reason` and an optional `note`.

### Retry per step

Python enforces the limit. A retry past the limit is a stop.

| Step | Retry | Limit |
| --- | --- | --- |
| Extraction session | Starts it again with the same prompt. A note would break parity with the skill's test runs. | 1 ($1.50 to $3 each) |
| Game model proposal | Runs it again. The reader call already tries 3 times inside. | 1 |
| Analysis round | Resumes the same session with the Supervisor's note | 1 |
| Output check | A repair round with the failed items and the Supervisor's note. The Supervisor chooses repair or stop. | 2, as before |

### Stop, failure and checkpoints

- A stop ends the run as `failed`, with the Supervisor's reason as the error. There is no new run state, so the API states stay the same.
- When the Supervisor itself fails (a crash, a timeout, an answer of the wrong form, its budget used up), the run follows the old fixed rule and records a `supervisor_failed` event. An extraction that cost $3 is not lost to a Supervisor error.
- Before a checkpoint the Supervisor decides as at any other boundary. A waiting run shows its last reason, so the person sees the Supervisor's view of the files. After the person continues, the next summary includes their steering. The Supervisor cannot make a run wait at a checkpoint the person did not ask for.

### Record

- `events.jsonl`: a `supervisor_decision` event per decision, with the text `<step>: <decision>: <reason>`, and `supervisor_failed`.
- `run.json` and `GET /api/runs/{id}`: `supervisor_decisions` (a list of step, decision, reason and time), `supervisor_session_id`, `supervisor_model` and `supervisor_cost_usd`. The run's total cost includes the Supervisor.

### Model and budget

`INNERGAMES_SUPERVISOR_MODEL`, `sonnet` by default at effort medium (ADR 0009), with a budget of $2 per run. A run already costs $5 to $10; Opus as Supervisor would add much to that.

## Options

| Option | For | Against |
| --- | --- | --- |
| Python drives, the Supervisor decides at each boundary (chosen) | Step order, checkpoints, cancel and restart stay deterministic; tests use fakes | The Supervisor only sees what each boundary gives it |
| The Supervisor drives and calls each step as a tool | It can choose any order | Checkpoint waits of hours, cancel and restart depend on one long LLM session; every path needs a recorded stream |
| A new call per boundary with a summary of the run so far | No session to resume | No session sees the whole run, which is the problem this solves |
| Fail the run when the Supervisor fails | Simple | An expensive extraction is lost to a Supervisor error |
| Fixed pipeline, as before | Cheap and predictable | Nothing checks a step's output against the next step |

## Consequences

- Built in #148, after #177 (one Run module with a step seam) and the move of the run code to `run/` (ADR 0011).
- `claude.py` gets a fourth kind, `supervisor` (ADR 0015), and one recorded stream for it.
- `run.json` and the run API get the Supervisor fields above. #180 (per-step results) can later move them into the step results.
- Revisit this ADR if the Supervisor adds cost without catching errors.
- This replaces the earlier versions of this ADR: one adapter per provider (15 October 2026) and one orchestrator (30 November 2026).

## Sources

- Issue #148, and #177, #179 and #180 of the architecture review (#162).
- ADR 0009, 0011, 0013, 0014 and 0015.

The short version for agents is [`context/decisions/0008-one-orchestrator.md`](https://github.com/innergames-prototyping/innergames-prototyping/blob/staging/context/decisions/0008-one-orchestrator.md).
