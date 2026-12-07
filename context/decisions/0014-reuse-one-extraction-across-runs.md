# 0014. Reuse one extraction across runs

Status: accepted (2026-12-07)

## Decision

A new run on PDFs that an earlier run already extracted reuses that extraction without asking. The run folders are the only store.

## Why

- An extraction costs $1.50 to $3 and 10 to 15 minutes.
- Two extractions of the same PDFs can differ, so analyses on separate extractions are not comparable.

## Rules

- The key is the hash of the PDF contents (file names and order ignored), `skill_version` and `agent_model` (the extraction skill's orchestrator). Do not add the reader model.
- A source run finished its extraction with `rules.md` and `components.json` and passed checkpoint A if it had one. Ignore how its analysis ended.
- A run without `skill_version` or `agent_model` is never a source run. A run with both but no stored key counts: hash the PDFs in its `input/`.
- Of the runs that match, take a run with files corrected at checkpoint A first, then the newest. Record the correction in `run.json`. A run without that record counts as uncorrected.
- Reuse by default. The form field `new_extraction=true` on `POST /api/runs` forces a new extraction. Record `source_run` and add an event that names it.
- `POST /api/extractions` always extracts. Reuse applies only to runs with an analysis.
- When a run that reuses waits at checkpoint A, steering changes its own copy, never the source run. That run is a source run only when its files were corrected at A.
- Allow checkpoint A on a run that reuses through `POST /api/runs`. `POST /api/runs/analysis` keeps refusing checkpoint A.
- Store the key in `run.json` and find the source run by scanning the run folders. Do not add SQLite or Redis for this.
- Never delete an extraction because the skill version or model changed.

## Consequences

- A run that reuses has no extraction cost or time.
- Builds on `skill_version` and `agent_model` in `run.json` (#143, PR #153).
