# 0008. A Supervisor checks every step of a run

Status: accepted (2026-12-18)

## Decision

The run code stays the state machine of a run. After each step it asks one Supervisor session per run to continue, retry or stop, and does what it answers. Only Anthropic models, through the Claude Agent SDK (ADR 0013).

## Why

- No single session sees the whole run, so nothing notices when one step's output does not fit the next.
- One place decides what happens when a step fails.
- Python keeps the step order, the checkpoints, cancel, restart and the one-run slot, so these do not depend on a long LLM session and tests do not need a recorded Supervisor stream for every path.

## Rules

- Call the run-level session the Supervisor. "Orchestrator" means only the extraction skill's own session.
- The steps are: the extraction session, the game model proposal, each analysis round (the first, the one after checkpoint B, each repair round) and the output check. A checkpoint is not a step.
- Every run kind has a Supervisor: `POST /api/runs`, `POST /api/runs/analysis` and `POST /api/extractions`.
- One Supervisor session per run. Resume it at each step boundary; keep its id in `run.json`.
- Before the Supervisor is asked, Python checks what it can: the files exist, the JSON parses, the session result has no error. The Supervisor judges fit and quality.
- The Supervisor gets a short summary per boundary (step, outcome, cost, files written) and `Read`, `Grep` and `Glob` on the run folder behind the guard. No `Bash`, `Write` or `Edit`.
- Its brief is one system prompt file in `run/` with a short check list per step. It answers through an answer schema: `decision` (`continue`, `retry`, `stop`), `reason` and an optional `note`.
- Python enforces a retry limit per step. A retry past the limit is a stop.

  | Step | Retry | Limit |
  | --- | --- | --- |
  | Extraction session | Start it again with the same prompt, without a note (parity with the skill's test runs) | 1 |
  | Game model proposal | Run it again | 1 |
  | Analysis round | Resume the same session with the Supervisor's note | 1 |
  | Output check | A repair round with the failed items and the Supervisor's note; the Supervisor chooses repair or stop | 2 |

- A stop ends the run as `failed` with the Supervisor's reason in `error`. Add no run state.
- When the Supervisor fails (crash, timeout, answer of the wrong form, budget used up), follow the fixed rule: continue on success, a repair round on a failed output check within the limit, stop on error. Add a `supervisor_failed` event.
- At a boundary before a checkpoint the Supervisor decides as at any other boundary. A waiting run shows its last reason. After a person continues, the next summary includes the steering. The Supervisor cannot make a run wait at a checkpoint that is not in `verify`.
- A run with a source run does not check the copied extraction again. Its first summary names the source run; its first boundary is after the first analysis round.
- Write each decision as a `supervisor_decision` event with the text `<step>: <decision>: <reason>`.
- Record in `run.json` and `GET /api/runs/{id}`: `supervisor_decisions` (a list of `{step, decision, reason, at}`), `supervisor_session_id`, `supervisor_model` and `supervisor_cost_usd`. The run's total cost includes `supervisor_cost_usd`.
- The model is a setting (ADR 0009). The Supervisor's budget is $2 per run.
- Start the Supervisor through `claude.py` as its own kind (ADR 0015).
- Use only Anthropic models. Do not add another provider, LiteLLM, LangChain or OpenRouter.

## Consequences

- Built in #148, after #177 (one Run module with a step seam) and the move of the run code to `run/` (ADR 0011).
- `claude.py` gets a `supervisor` kind and one recorded stream for it.
- #180 (per-step results) can later move the Supervisor fields into the step results.
- Revisit this ADR if the Supervisor adds cost without catching errors.
