# 0014. Reuse one extraction across runs

**Status:** accepted (2026-12-07)

## Context

A person who wants several analyses of one game starts several runs on the same PDFs. Each run extracts the PDFs again. An extraction costs about $1.50 to $3 and 10 to 15 minutes (Game of the Goose: $1.46, 9.5 min; Lethal Dungeon: $2.97, 14 min). Two extractions of the same PDFs can give different component lists, so the analyses of those runs are not comparable.

`POST /api/runs/analysis` with `source_run` already starts an analysis on an earlier run's extraction (#133), but the person must know that run's id.

## Decision

The backend finds the source run itself and reuses its extraction without asking.

- **Key.** Two extractions are the same when they have the same hash of the PDF contents (file names and order ignored), the same skill version and the same model of the extraction skill's orchestrator (`agent_model` in `run.json`). The reader model is not in the key: it makes only the game model proposal, which does not go to the analysis. The models of the skill's own calls are in the skill files, so the skill version covers them.
- **Source run.** A run can be the source run when its extraction finished with `rules.md` and `components.json`, and it passed checkpoint A if it had one. How its analysis ended does not matter. A run without `skill_version` or `agent_model` in `run.json` (from before #153) is never a source run. A run that has both but no stored key (from #153 until #164) still counts: the lookup hashes the PDFs in its `input/`.
- **Corrected first.** When a person replaced files at checkpoint A, the corrected version is reused. Of the runs that match, a corrected one goes before an uncorrected one, then the newest. `run.json` records the correction in a field that #164 adds. A run corrected before that field existed counts as uncorrected: steering wrote over its files and left no record.
- **Without asking.** A run reuses by default. The form field `new_extraction` on `POST /api/runs` forces a new extraction. A request for only an extraction (`POST /api/extractions`) always extracts. The run records `source_run`, and an event names the run it reused.
- **Checkpoint A on a run that reuses.** When the person asks to verify A, the run waits at A with the copied files. Steering changes the copy in the new run, never the source run. A run that reuses is a source run itself only when a person corrected its files at A. For a run that reuses through `POST /api/runs`, `start_analysis` no longer refuses checkpoint A. `POST /api/runs/analysis` still refuses it: there the person chose the source run.
- **Store.** Only the run folders. Each `run.json` records its key, and the lookup scans the runs. The run folders stay the source of truth (#146).
- **Invalidation.** A new skill version or agent model gives a new key, so no old extraction matches. The backend deletes nothing.

## Options

| Option | For | Against |
| --- | --- | --- |
| Key: PDF hash + skill version + agent model (chosen) | Needs nothing from the person. A skill or model change gives a new extraction. | Runs from before #153 are never reused. |
| Key: PDF hash only | Old runs count too. | A run gets an extraction from an old skill or another model. |
| Key: a game id (#146) | Groups runs per game. | The person must name the game, and a changed PDF keeps the same id. |
| Store: run folders only (chosen) | No new parts. One run at a time, so no race. | The lookup reads every `run.json`. |
| Store: SQLite index | Fast lookup, and the run list can filter. | A second copy of the run data to keep in step. Waits for the run index of #146. |
| Store: Redis | Fast. | Keeps data in memory, needs its own persistence and container. |
| Reuse without asking (chosen) | No extra step. Same extraction, so the analyses are comparable. | A wrong correction goes to every later run until someone forces a new extraction. |
| Offer the reuse, the person confirms | The person always knows. | An extra step on every run. |
| Reuse only uncorrected extractions | A correction stays in its own run. | The next run loses the person's correction. |

## Consequences

- A correction at checkpoint A goes to every later run on the same PDFs. To stop that, a person forces a new extraction.
- A run that reuses has no extraction cost and no extraction time.
- The key uses `skill_version` and `agent_model`, which #143 (PR #153) added to each run.
- When the run index of #146 comes, it can hold the key. The run folders stay the source of truth.
- A cache of the game model or the simulation code is not part of this decision. #20 is replaced by this decision.

## Sources

- Issue #159 (this decision), #133 (`source_run`), #143 and PR #153 (versions in each run), #146 (backlog after the demo), #20 (the earlier cache idea).
- `backend/app/extraction/runs.py` (`start_analysis`, steering at checkpoint A) and `backend/app/extraction/run_store.py`.

The short version for agents is [`context/decisions/0014-reuse-one-extraction-across-runs.md`](https://github.com/innergames-prototyping/innergames-prototyping/blob/staging/context/decisions/0014-reuse-one-extraction-across-runs.md).
