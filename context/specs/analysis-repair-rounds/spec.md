# Repair rounds after a failed output check

Story: #166

Status: ready

## Spec

- Behaviour: when the output check of an analysis fails, the run does not end yet. The same analysis session gets the failed items and fixes them. Then the output check runs again. This is a repair round. A run gets at most 2 repair rounds, without a person, also when the run has `verify` on.
- A repair round starts only when the output check fails (exit 1). A pass ends the run as `done`. A check that could not finish (exit 2), a session that ended with an error, or a session that stopped at checkpoint B never start a repair round. WARN items never start one.
- The repair message lists only the FAIL items, each with its id, message and fix (when it has one). It tells the session to fix the engine, the runner or the code that writes the output and to run again what it produces (parameters may change), never to edit per-game records, zips, ledger batches or computed numbers directly, to regenerate the summary files and `run_manifest.json` from the re-run, and to end with a new RUNLOG line (rule of issue #173: run output is only produced again by running code). A repair reply without a RUNLOG line falls back to the earlier RUNLOG, for the output check (so L1 to L3 still run) and for `analysis_runlog`.
- Each round adds an event `repair n/2: <ids>`. The run status counts the repair rounds. The cost of each round is added to the analysis cost.
- When items still fail after the last round, the run ends `failed` and the error names the failed item ids.
- Cancelling during a repair round cancels the run, as during the session.
- Out of scope: changing the kit (the `00*` files, their hashes, `check_outputs.py`), giving the session `check_outputs.py`, fixing the causes of M7, H7, P1 or S1, UI changes.

Success criteria:

- [x] First output fails, the repair round passes: the run ends `done` with 1 repair round.
- [x] Output still fails after 2 repair rounds: the run ends `failed` and the error names the failed ids.
- [x] Exit 2 and a session error end the run `failed` without a repair round.
- [x] The repair message has the FAIL items and no PASS or WARN items.
- [x] One `repair n/2` event per round; the analysis cost includes each round.
- [x] A run whose first output passes is unchanged.
- [x] `GLOSSARY.md` has "Output check" and "Repair round".

## Plan

- `backend/app/analysis/repair.py`: reads the FAIL items from `check.json`, builds the repair message and resumes the session with it (`SessionStart(prompt, resume=session_id)`, as `resume_analysis` does).
- `backend/app/extraction/run_phases.py`: the repair loop after each analysis session, also after checkpoint B. The repair function is injected next to `analyse` and `resume`.
- `backend/app/extraction/run_models.py`: `RunStatus.analysis_repair_rounds` and the event kind `repair_started`.
- Docs: `docs/backend/pipeline-flow.md`, `GLOSSARY.md`.
- Decisions: [0012](../../decisions/0012-tests-use-recorded-llm-responses.md), tests use fake sessions and recorded `check.json` items.

## Tasks

1. [x] Task: read the FAIL items from `check.json` and build the repair message; resume the same session with it.
   Check: `uv run pytest tests/test_repair_rounds.py -k "prompt or resumes or check_json"`.
2. [x] Task: repair loop in the run, event kind, repair round count, cost.
   Check: `uv run pytest tests/test_repair_rounds.py tests/test_run_events.py`.
3. [x] Task: document the repair round in `pipeline-flow.md` and `GLOSSARY.md`.
   Check: read the diff.

## Done

- [x] Every task and its check passes.
- [x] Every success criterion in Spec is met.
- [x] The full test suite passes.
- [ ] Status at the top is `done`.
