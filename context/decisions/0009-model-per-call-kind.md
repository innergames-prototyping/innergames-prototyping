# 0009. One model setting per kind of call

Status: proposed (2026-11-30)

## Decision

Each kind of Claude call the backend starts has its own model setting: the extraction skill's orchestrator, the game model proposal, the analysis session and the Supervisor (ADR 0008). Only Anthropic models.

## Why

- A strong model for every call costs too many tokens. Reader calls are many and simple (#102).

## Rules

- Read the model from `backend/app/settings.py`. Do not write a model name in other backend code.
- A model change is a configuration change, not a code change.

## Consequences

- Defaults: `opus` for the extraction orchestrator, `haiku` for the proposal, `claude-opus-5-5` for the analysis, `sonnet` at effort medium for the Supervisor (`INNERGAMES_SUPERVISOR_MODEL`).
- The extraction skill picks the models of its own calls (Haiku readers, Sonnet checks, Opus whole-page reads); they are not in `settings.py`.
